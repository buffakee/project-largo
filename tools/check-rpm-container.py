#!/usr/bin/python3
"""Clean Fedora dependency/repository proof in a disposable rootless container.

Pulls the official Fedora 44 image. Only the local RPM directory is mounted,
read-only. This local unsigned repository disables signature checking INSIDE
the throwaway container only; it is not the production signing model. No host
package manager, display, account or repository is changed.
"""
import argparse
import base64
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
if ! test -x /usr/bin/pkill; then
  runuser -u largo-fresh -- env HOME=/home/largo-fresh GSETTINGS_BACKEND=memory \
    XDG_CURRENT_DESKTOP=GNOME DBUS_SESSION_BUS_ADDRESS=unix:path=/nonexistent \
    python3 -B /checks/rpm-palette-check.py --process-tools
  # Retain the finding, then continue on an explicit GNOME process-tools baseline.
  # This is not represented as a successful dependency-only public RPM install.
  dnf --assumeyes --setopt=install_weak_deps=False install procps-ng
fi
rpm -q project-largo gnome-shell gtk3 gtk4 noctalia qt5ct qt6ct procps-ng
runuser -u largo-fresh -- env HOME=/home/largo-fresh GSETTINGS_BACKEND=memory \
  XDG_CURRENT_DESKTOP=GNOME DBUS_SESSION_BUS_ADDRESS=unix:path=/nonexistent \
  python3 -B /checks/rpm-palette-check.py
if [[ "$PICKER_LIVE" == 1 && "$DESKTOP_FIXES" == 0 ]]; then
  dnf --assumeyes --setopt=install_weak_deps=False install python3-pillow
  runuser -u largo-fresh -- env HOME=/home/largo-fresh GSETTINGS_BACKEND=memory \
    python3 -B /checks/check-picker-live.py --installed
fi
if [[ "$PREVIEWS" == 1 ]]; then
  dnf --assumeyes --setopt=install_weak_deps=False install python3-pillow
  runuser -u largo-fresh -- env HOME=/home/largo-fresh GSETTINGS_BACKEND=memory \
    python3 -B /checks/check-preview.py --package-root /usr/share/project-largo --output /tmp/native-previews
  printf '%s\n' 'LARGO-PASS: installed native GTK4/Qt6 previews, all presets, unsaved 2x draft and cancellation'
fi
if [[ "$DESKTOP_FIXES" == 1 ]]; then
  useradd --create-home largo-cursor
  runuser -u largo-cursor -- env HOME=/home/largo-cursor GSETTINGS_BACKEND=memory \
    python3 -B /checks/rpm-palette-check.py --cursor
  dnf --assumeyes --setopt=install_weak_deps=False install qdirstat dbus-daemon python3-pillow mesa-vulkan-drivers gcc-c++ qt5-qtbase-devel qt6-qtbase-devel
  mkdir -p /var/tmp/largo-native-qt/tools
  cp /checks/check-qt.py /checks/qt-probe.cpp /var/tmp/largo-native-qt/tools/
  ln -s /usr/share/project-largo/src /var/tmp/largo-native-qt/src
  ln -s /usr/share/project-largo/assets /var/tmp/largo-native-qt/assets
  runuser -u largo-fresh -- env HOME=/home/largo-fresh GSETTINGS_BACKEND=memory \
    python3 -B /var/tmp/largo-native-qt/tools/check-qt.py
  mkdir -p /run/dbus
  dbus-daemon --system --fork
  /usr/lib/systemd/systemd-logind > /var/tmp/largo-logind.log 2>&1 &
  for attempt in {1..100}; do
    if busctl --system status org.freedesktop.login1 > /dev/null 2>&1; then break; fi
    sleep 0.1
  done
  busctl --system status org.freedesktop.login1 || { python3 -c 'from pathlib import Path;print(Path("/var/tmp/largo-logind.log").read_text())'; exit 1; }
  if [[ "$ZED_RUNTIME" == 1 ]]; then
    ln -s /opt/zed.app/bin/zed /usr/local/bin/zed
    runuser -u largo-fresh -- env HOME=/home/largo-fresh /usr/local/bin/zed --version
  fi
  runuser -u largo-fresh -- env HOME=/home/largo-fresh GSETTINGS_BACKEND=memory \
    XDG_CURRENT_DESKTOP=GNOME dbus-run-session -- python3 -B /checks/rpm-decoration-check.py
fi
rpm -e project-largo
test ! -e /usr/bin/project-largo
test -f /home/largo-test/.local/state/oma-theme/project-largo-install/provenance.json
set +e
runuser -u largo-fresh -- env HOME=/home/largo-fresh GSETTINGS_BACKEND=memory \
  /home/largo-fresh/.local/bin/project-largo list > /var/tmp/removed-launch.log 2>&1
code=$?
set -e
test "$code" -ne 0
python3 -c 'from pathlib import Path;assert "RPM has been removed" in Path("/var/tmp/removed-launch.log").read_text()'
printf '%s\n' 'LARGO-PASS: RPM removal retains personal configuration'
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('old', type=Path)
    parser.add_argument('new', type=Path)
    parser.add_argument('--image', default=IMAGE)
    parser.add_argument('--log', type=Path, default=ROOT / 'build/rpm/container-check.log')
    parser.add_argument('--desktop-fixes', action='store_true', help='Run private GNOME/QDirStat decoration check against a candidate RPM')
    parser.add_argument('--picker-live', action='store_true', help='Render one persistent Largo picker across palette/Vanilla changes on stock GTK4')
    parser.add_argument('--previews', action='store_true', help='Render every installed preset with stock GTK4 and native Qt6')
    parser.add_argument('--zed-runtime', type=Path, help='Optional existing native zed.app runtime to mount read-only for private Zed UI checks')
    args = parser.parse_args()
    old, new = args.old.resolve(strict=True), args.new.resolve(strict=True)
    if old.parent != new.parent:
        raise SystemExit('Put both local test RPMs in the same artifact directory')
    zed_mount = []
    if args.zed_runtime:
        runtime = args.zed_runtime.resolve(strict=True)
        if not args.desktop_fixes or not all((runtime / name).is_file() for name in ('bin/zed', 'libexec/zed-editor')):
            raise SystemExit('--zed-runtime requires --desktop-fixes and a native zed.app runtime')
        zed_mount = ['--volume', str(runtime) + ':/opt/zed.app:ro']
    name = 'largo-rpm-proof-' + uuid.uuid4().hex[:12]
    command = ['/usr/bin/podman', 'run', '--rm', '--init', '--name', name, '--user=0',
               *zed_mount,
               '--security-opt=label=disable', '--volume', str(old.parent) + ':/rpms:ro',
               '--volume', str(ROOT / 'tools/rpm-palette-check.py') + ':/checks/rpm-palette-check.py:ro',
               '--volume', str(ROOT / 'tools/rpm-decoration-check.py') + ':/checks/rpm-decoration-check.py:ro',
               '--volume', str(ROOT / 'tools/check-qt.py') + ':/checks/check-qt.py:ro',
               '--volume', str(ROOT / 'tools/qt-probe.cpp') + ':/checks/qt-probe.cpp:ro',
               '--volume', str(ROOT / 'tools/check-picker-live.py') + ':/checks/check-picker-live.py:ro',
               '--volume', str(ROOT / 'tools/check-preview.py') + ':/checks/check-preview.py:ro',
               '--env', 'OLD=' + old.name, '--env', 'NEW=' + new.name,
               '--env', 'DESKTOP_FIXES=' + ('1' if args.desktop_fixes else '0'),
               '--env', 'ZED_RUNTIME=' + ('1' if args.zed_runtime else '0'),
               '--env', 'PICKER_LIVE=' + ('1' if args.picker_live else '0'),
               '--env', 'PREVIEWS=' + ('1' if args.previews else '0'),
               args.image, '/bin/bash', '-c', SCRIPT]
    log = args.log.resolve()
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        with log.open('w') as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, text=True, timeout=1800)
        output = log.read_text()
        for line in output.splitlines():
            if line.startswith('LARGO-SCREENSHOT: '):
                _, label, data = line.split(' ', 2)
                picker_labels = ('picker-largo', 'picker-bubblegum', 'picker-vanilla-light',
                                 'picker-vanilla-dark', 'picker-everforest', 'picker-restored')
                if label not in ('qdirstat', 'zed', 'zed-bubblegum', 'zed-largo-resumed',
                                  'picker-largo', 'picker-bubblegum', 'picker-vanilla-light',
                                  'picker-vanilla-dark', 'picker-everforest', 'picker-restored',
                                  'picker-app-themes', 'picker-login-screen') and not (
                                      label.endswith('-dialog') and label[:-7] in picker_labels):
                    raise ValueError('Unexpected private desktop screenshot label')
                image = log.with_name(log.stem + '-' + label + '.png')
                image.write_bytes(base64.b64decode(data, validate=True))
                print('Private desktop screenshot:', image)
        if result.returncode:
            diagnostic = '\n'.join(line for line in output.splitlines() if not line.startswith('LARGO-SCREENSHOT: '))
            raise SystemExit('Clean-container RPM check failed. Log: ' + str(log) + '\n' + diagnostic[-6500:])
        for line in output.splitlines():
            if line.startswith(('LARGO-PASS:', 'LARGO-FINDING:', 'LARGO-SCOPE:')):
                print(line)
        digest = subprocess.run(['/usr/bin/podman', 'image', 'inspect', args.image, '--format', '{{.Digest}}'],
                                capture_output=True, text=True, check=True).stdout.strip()
        print('Fedora image:', digest)
        print('Full log:', log)
        print('No host install, public repository, production signature or interactive GNOME Software claim.')
    finally:
        subprocess.run(['/usr/bin/podman', 'rm', '--force', name], capture_output=True)


if __name__ == '__main__':
    main()
