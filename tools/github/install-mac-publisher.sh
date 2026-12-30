#!/bin/bash
# Install the owner-reviewed publisher from this checkout. Run once with sudo.
set -euo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
umask 077

if [[ "$(/usr/bin/uname -s)" != Darwin || "$EUID" != 0 || $# != 4 || -z "${SUDO_USER:-}" || "$SUDO_USER" == root ]]; then
    printf '%s\n' 'Usage: sudo /bin/bash install-mac-publisher.sh RUNNER APP_ID INSTALLATION_ID KEY_PATH' >&2
    exit 1
fi

runner=$1
app_id=$2
installation_id=$3
key=$4
account=_fava_publisher
home='/Library/Application Support/Fava Mac Publisher'
label=org.fava.mac-publisher
plist="/Library/LaunchDaemons/$label.plist"
python=/Library/Developer/CommandLineTools/usr/bin/python3
source_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"

if [[ "$runner" != "$SUDO_USER" || ! "$app_id" =~ ^[1-9][0-9]*$ || ! "$installation_id" =~ ^[1-9][0-9]*$ || "$key" != /* || ! -f "$key" || -L "$key" || ! -x "$python" ]]; then
    printf '%s\n' 'Supply the current simulator account, numeric IDs, an absolute key path and Apple Command Line Tools.' >&2
    exit 1
fi
runner_uid="$(/usr/bin/id -u "$runner")"
if [[ "$(/usr/bin/stat -f '%u:%Lp' "$key")" != "$runner_uid:600" || "$key" == "$source_dir/"* ]]; then
    printf '%s\n' 'The key must be owned by the simulator account, mode 600 and outside the checkout.' >&2
    exit 1
fi

if [[ -e "$home" || -e "$plist" ]] ||
    /usr/bin/dscl . -read "/Users/$account" >/dev/null 2>&1 ||
    /usr/bin/dscl . -read "/Groups/$account" >/dev/null 2>&1; then
    printf '%s\n' 'A Fava publisher installation already exists. Inspect it before provisioning again.' >&2
    exit 1
fi

used_ids="$(/usr/bin/dscl . -list /Users UniqueID; /usr/bin/dscl . -list /Groups PrimaryGroupID)"
service_id=''
for (( n=499; n>=400; n-- )); do
    if ! /usr/bin/awk -v id="$n" '$2 == id {found=1} END {exit !found}' <<<"$used_ids"; then
        service_id=$n
        break
    fi
done
[[ -n "$service_id" ]] || { printf '%s\n' 'No unused local service UID/GID was found.' >&2; exit 1; }

/usr/bin/dscl . -create "/Groups/$account" PrimaryGroupID "$service_id"
/usr/bin/dscl . -create "/Groups/$account" Password '*'
/usr/bin/dscl . -create "/Users/$account" UniqueID "$service_id"
/usr/bin/dscl . -create "/Users/$account" PrimaryGroupID "$service_id"
/usr/bin/dscl . -create "/Users/$account" RealName 'Fava Mac CI Publisher'
/usr/bin/dscl . -create "/Users/$account" NFSHomeDirectory /var/empty
/usr/bin/dscl . -create "/Users/$account" UserShell /usr/bin/false
/usr/bin/dscl . -create "/Users/$account" IsHidden 1
/usr/bin/dscl . -create "/Users/$account" Password '*'

/usr/bin/install -d -o root -g wheel -m 0755 "$home" "$home/lib"
/usr/bin/install -d -o "$runner" -g "$account" -m 2750 "$home/inbox"
/usr/bin/install -d -o "$account" -g "$account" -m 0700 "$home/state" "$home/credentials"
for name in mac_reporter.py mac_evidence.py mac_queue.py; do
    /usr/bin/install -o root -g wheel -m 0644 "$source_dir/.github/checks/$name" "$home/lib/$name"
done

temp_plist="$(/usr/bin/mktemp /private/tmp/fava-publisher.XXXXXXXX)"
trap '/bin/rm -f "$temp_plist"' EXIT
cat >"$temp_plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$label</string>
  <key>UserName</key><string>$account</string>
  <key>GroupName</key><string>$account</string>
  <key>ProgramArguments</key>
  <array>
    <string>$python</string><string>-E</string><string>-S</string><string>-B</string>
    <string>$home/lib/mac_reporter.py</string><string>publish-pending</string>
    <string>--inbox</string><string>$home/inbox</string>
    <string>--state</string><string>$home/state</string>
    <string>--runner-uid</string><string>$runner_uid</string>
  </array>
  <key>WorkingDirectory</key><string>$home/lib</string>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key><string>/usr/bin:/bin</string>
    <key>DEVELOPER_DIR</key><string>/Library/Developer/CommandLineTools</string>
    <key>FAVA_MAC_CHECK_APP_ID</key><string>$app_id</string>
    <key>FAVA_MAC_CHECK_INSTALLATION_ID</key><string>$installation_id</string>
    <key>FAVA_MAC_CHECK_KEY_FILE</key><string>$home/credentials/app.pem</string>
  </dict>
  <key>StartInterval</key><integer>30</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$home/state/publisher.log</string>
  <key>StandardErrorPath</key><string>$home/state/publisher-error.log</string>
</dict>
</plist>
PLIST
/usr/bin/plutil -lint "$temp_plist"

probe="$(/usr/bin/sudo -u "$runner" /usr/bin/mktemp "$home/inbox/.permissions.XXXXXXXX")"
/usr/bin/sudo -u "$runner" /bin/chmod 0640 "$probe"
if ! /usr/bin/sudo -u "$account" /bin/test -r "$probe"; then
    /bin/rm -f "$probe"
    printf '%s\n' 'The publisher could not read a queue file from the simulator account.' >&2
    exit 1
fi
/bin/rm -f "$probe"

/bin/mv "$key" "$home/credentials/app.pem"
/usr/sbin/chown "$account:$account" "$home/credentials/app.pem"
/bin/chmod 0600 "$home/credentials/app.pem"
/usr/bin/sudo -u "$account" /bin/test -r "$home/credentials/app.pem"
if /usr/bin/sudo -u "$runner" /bin/test -r "$home/credentials/app.pem"; then
    printf '%s\n' 'The simulator account can read the moved key. Publisher installation stopped.' >&2
    exit 1
fi
/usr/bin/install -o root -g wheel -m 0644 "$temp_plist" "$plist"
/bin/launchctl bootstrap system "$plist"
/bin/launchctl print "system/$label" >/dev/null
printf 'Installed %s. Simulator inbox: %s/inbox\n' "$label" "$home"
