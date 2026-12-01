#!/usr/bin/python3
"""Clean Fedora dependency/repository proof in a disposable rootless container.

Pulls the official Fedora 44 image. Only the local RPM directory is mounted,
read-only. This local unsigned repository disables signature checking INSIDE
the throwaway container only; it is not the production signing model. No host
package manager, display, account or repository is changed.
"""
import argparse
from pathlib import Path
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[1]
IMAGE = 'registry.fedoraproject.org/fedora:44'
SCRIPT = r'''
set -euo pipefail
dnf --assumeyes --setopt=install_weak_deps=False install createrepo_c shadow-utils
mkdir -p /var/tmp/largo-proof-repo
cp "/rpms/$OLD" /var/tmp/largo-proof-repo/
createrepo_c /var/tmp/largo-proof-repo
printf '%s\n' '[largo-proof]' 'name=Local unsigned Largo test only' \
  'baseurl=file:///var/tmp/largo-proof-repo' 'enabled=1' 'gpgcheck=0' \
  > /etc/yum.repos.d/largo-proof.repo
dnf --assumeyes --setopt=install_weak_deps=False install project-largo
useradd --create-home largo-test
runuser -u largo-test -- env HOME=/home/largo-test GSETTINGS_BACKEND=memory \
  /usr/bin/project-largo --prepare-user
runuser -u largo-test -- env HOME=/home/largo-test GSETTINGS_BACKEND=memory \
  /usr/bin/project-largo list
set +e
runuser -u largo-test -- env HOME=/home/largo-test GSETTINGS_BACKEND=memory \
  /usr/bin/project-largo integrations setup --app qt6 --json
code=$?
set -e
[[ $code -eq 0 || $code -eq 2 ]]
test -f /home/largo-test/.config/qt6ct/colors/project-largo.conf
printf '%s\n' 'LARGO-PASS: clean repository install, dependencies and normal-user Qt setup'
cp "/rpms/$NEW" /var/tmp/largo-proof-repo/
createrepo_c --update /var/tmp/largo-proof-repo
runuser -u largo-test -- env HOME=/home/largo-test GSETTINGS_BACKEND=memory \
  python3 -c 'import sys;sys.path.insert(0,"/usr/share/project-largo/src");import updates;r=updates.check();print(r);assert r["available"],r'
dnf --assumeyes --refresh upgrade project-largo
runuser -u largo-test -- env HOME=/home/largo-test GSETTINGS_BACKEND=memory \
  /usr/bin/project-largo --prepare-user
runuser -u largo-test -- env HOME=/home/largo-test GSETTINGS_BACKEND=memory \
  python3 -c 'import sys;sys.path.insert(0,"/usr/share/project-largo/src");import updates;r=updates.check();print(r);assert not r["available"] and "up to date" in r["detail"],r'
runuser -u largo-test -- env HOME=/home/largo-test GSETTINGS_BACKEND=memory \
  python3 -c 'import json,pathlib,sys;sys.path.insert(0,"/usr/share/project-largo/src");import appearance;p=pathlib.Path.home()/".local/state/oma-theme/project-largo-install/provenance.json";r=json.loads(p.read_text());assert r["planned_files"]<200;assert appearance.shared_assets() is not None;print("LARGO-PASS: bounded shared-asset account setup",r["planned_files"])'
runuser -u largo-test -- env HOME=/home/largo-test GSETTINGS_BACKEND=memory \
  python3 -c 'import pathlib,runpy;from gi.repository import Gio;home=pathlib.Path.home();m=runpy.run_path(str(home/".config/noctalia/yamis-colour.py"));source=m["PACKAGE_SOURCE"];assert (source/"index.theme").is_file();before=(source/"index.theme").read_bytes();out=home/".cache/largo-shared-icons-check";m["render"](source,out,"#123456");assert (source/"index.theme").read_bytes()==before;assert (out/"index.theme").is_file();print("LARGO-PASS: read-only shared YAMIS source renders user-owned palette icons")'
printf '%s\n' 'LARGO-PASS: real user update discovery, DNF repository upgrade and account migration'
useradd --create-home largo-fresh
runuser -u largo-fresh -- env HOME=/home/largo-fresh GSETTINGS_BACKEND=memory \
  /usr/bin/project-largo --prepare-user
runuser -u largo-fresh -- env HOME=/home/largo-fresh GSETTINGS_BACKEND=memory \
  python3 -c 'import json,pathlib;h=pathlib.Path.home();r=json.loads((h/".local/state/oma-theme/project-largo-install/provenance.json").read_text());assert r["planned_files"]<200;assert not (h/".local/share/icons/yet-another-monochrome-icon-set").exists();assert not (h/".local/share/project-largo/wallpapers").exists();print("LARGO-PASS: fresh hotfix account uses shared assets",r["planned_files"])'
rpm -e project-largo
test ! -e /usr/bin/project-largo
test -f /home/largo-test/.local/state/oma-theme/project-largo-install/provenance.json
printf '%s\n' 'LARGO-PASS: RPM removal retains personal configuration'
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old', type=Path)
    parser.add_argument('new', type=Path)
    args = parser.parse_args()
    old, new = args.old.resolve(strict=True), args.new.resolve(strict=True)
    if old.parent != new.parent:
        raise SystemExit('Put both local test RPMs in the same artifact directory')
    name = 'largo-rpm-proof-' + uuid.uuid4().hex[:12]
    command = ['/usr/bin/podman', 'run', '--rm', '--name', name, '--user=0',
               '--security-opt=label=disable', '--volume', str(old.parent) + ':/rpms:ro',
               '--env', 'OLD=' + old.name, '--env', 'NEW=' + new.name,
               IMAGE, '/bin/bash', '-c', SCRIPT]
    log = ROOT / 'build/rpm/container-check.log'
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=900)
        log.write_text(result.stdout + result.stderr)
        if result.returncode:
            raise SystemExit('Clean-container RPM check failed. Log: ' + str(log) + '\n' + (result.stdout + result.stderr)[-6500:])
        for line in result.stdout.splitlines():
            if line.startswith('LARGO-PASS:'):
                print(line)
        digest = subprocess.run(['/usr/bin/podman', 'image', 'inspect', IMAGE, '--format', '{{.Digest}}'],
                                capture_output=True, text=True, check=True).stdout.strip()
        print('Fedora image:', digest)
        print('Full log:', log)
        print('No host install, public repository, production signature or interactive GNOME Software claim.')
    finally:
        subprocess.run(['/usr/bin/podman', 'rm', '--force', name], capture_output=True)


if __name__ == '__main__':
    main()
