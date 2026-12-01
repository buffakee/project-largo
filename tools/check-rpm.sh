#!/usr/bin/bash
# Real RPM transactions only inside an unprivileged namespace and disposable root.
# Dependencies are deliberately bypassed: this is NOT a clean Fedora GUI install.
set -euo pipefail
if [[ $# -lt 2 || $# -gt 4 ]]; then
    printf '%s\n' 'Usage: bash tools/check-rpm.sh OLD.rpm NEW.rpm [--gui|--interrupt-first] [EXISTING_TEMP_PARENT]' >&2
    exit 2
fi
old=$(realpath -- "$1")
new=$(realpath -- "$2")
gui=${3:-}
parent=${4:-${TMPDIR:-/tmp}}
helper="$(dirname -- "$(realpath -- "$0")")/rpm-account-check.py"
work=$(mktemp -d "$parent/largo-rpm-lifecycle-XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
chmod 755 "$work"
root="$work/root"
home="$work/home"
mkdir "$root" "$home"
for package in "$old" "$new"; do
    scripts=$(/usr/bin/rpm -qp --scripts "$package")
    [[ -z "$scripts" ]] || { printf '%s\n' 'Unexpected RPM scriptlets'; exit 1; }
done
# The install transaction creates its private RPM database. Explicit --initdb
# is not usable in some rootless RPM/user-namespace combinations.
/usr/bin/unshare --user --map-root-user /usr/bin/rpm --root "$root" --nodeps --noscripts --noplugins -i "$old"
first=$(/usr/bin/rpm --root "$root" -q --qf '%{EVR}' project-largo)
if [[ "$gui" == '--interrupt-first' ]]; then
    /usr/bin/python3 -B "$helper" interrupted "$root" "$home"
else
    /usr/bin/python3 -B "$helper" first "$root" "$home" "$gui"
fi
/usr/bin/unshare --user --map-root-user /usr/bin/rpm --root "$root" --nodeps --noscripts --noplugins -U "$new"
second=$(/usr/bin/rpm --root "$root" -q --qf '%{EVR}' project-largo)
[[ "$first" != "$second" ]] || { printf '%s\n' 'Second RPM did not upgrade the first'; exit 1; }
/usr/bin/python3 -B "$helper" upgrade "$root" "$home"
fresh="$work/fresh-home"
mkdir "$fresh"
/usr/bin/python3 -B "$helper" first "$root" "$fresh" "$gui"
/usr/bin/unshare --user --map-root-user /usr/bin/rpm --root "$root" --nodeps --noscripts --noplugins -e project-largo
/usr/bin/python3 -B "$helper" removed "$root" "$home"
printf '%s\n' "PASS: isolated RPM install/upgrade/erase: $first -> $second" \
    'No host RPM transaction; dependencies bypassed only in the disposable test root.'
