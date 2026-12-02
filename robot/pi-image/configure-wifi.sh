#!/usr/bin/env bash
set -Eeuo pipefail

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

[[ $# -eq 1 && -d "$1" ]] \
    || fail "Usage: $0 /path/to/mounted/system-boot"
command -v findmnt >/dev/null || fail "Missing host dependency: findmnt"

BOOT_PARTITION="$(cd "$1" && pwd)"
[[ "$(findmnt --noheadings --output LABEL --mountpoint "$BOOT_PARTITION" 2>/dev/null | tr -d '[:space:]')" == "system-boot" ]] \
    || fail "$BOOT_PARTITION is not a mounted system-boot partition."

read -r -p "Wi-Fi network name (SSID): " ssid
[[ -n "$ssid" ]] || fail "SSID cannot be empty."
ssid_bytes="$(LC_ALL=C printf '%s' "$ssid" | wc -c)"
(( ssid_bytes <= 32 )) || fail "SSID must be at most 32 bytes."

read -r -s -p "Wi-Fi password: " password
printf '\n'
password_bytes="$(LC_ALL=C printf '%s' "$password" | wc -c)"
(( password_bytes >= 8 && password_bytes <= 63 )) \
    || fail "Wi-Fi password must be 8 to 63 bytes (WPA/WPA2 personal)."

target="$BOOT_PARTITION/network-config"
if [[ -e "$target" ]]; then
    read -r -p "Replace existing $target? [y/N] " answer
    [[ "$answer" == [yY] ]] || fail "Existing network-config left unchanged."
fi

yaml_quote() {
    printf "'"
    printf '%s' "$1" | sed "s/'/''/g"
    printf "'"
}

temporary_file="$(mktemp "$BOOT_PARTITION/.network-config.XXXXXX")"
trap 'rm -f -- "$temporary_file"' EXIT
{
    printf 'network:\n  version: 2\n  ethernets:\n    eth0:\n      dhcp4: true\n      optional: true\n  wifis:\n    wlan0:\n      dhcp4: true\n      optional: true\n      access-points:\n        '
    yaml_quote "$ssid"
    printf ':\n          password: '
    yaml_quote "$password"
    printf '\n'
} > "$temporary_file"
mv -f -- "$temporary_file" "$target"
sync -f "$target"
trap - EXIT

printf 'Wi-Fi configuration written to %s.\n' "$target"
printf 'The password is stored in plain text on the SD card boot partition.\n'
