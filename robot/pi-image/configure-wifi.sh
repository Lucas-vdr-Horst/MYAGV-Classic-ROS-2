#!/usr/bin/env bash
set -Eeuo pipefail

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

[[ $# -le 1 ]] || fail "Usage: $0 [system-boot-mountpoint]"
command -v findmnt >/dev/null || fail "Missing host dependency: findmnt"

if [[ $# -eq 1 ]]; then
    [[ -d "$1" ]] || fail "Mountpoint does not exist: $1"
    BOOT_PARTITION="$(cd "$1" && pwd)"
else
    command -v lsblk >/dev/null || fail "Missing host dependency: lsblk"
    if mounted_partitions="$(findmnt --noheadings --raw --output SOURCE,TARGET --source LABEL=system-boot 2>/dev/null)"; then
        :
    else
        findmnt_status=$?
        (( findmnt_status == 1 )) \
            || fail "Could not search mounted filesystems for system-boot. Pass its mountpoint explicitly."
        mounted_partitions=""
    fi
    boot_mounts=()
    loop_mounts=()
    while IFS=' ' read -r source target; do
        [[ -n "$source" && -n "$target" ]] || continue
        device_types="$(lsblk --noheadings --inverse --output TYPE "$source" 2>/dev/null)" \
            || fail "Could not identify the device backing $target."
        target="$(printf '%b' "$target")"
        if grep -Fxq loop <<< "$device_types"; then
            loop_mounts+=("$target")
        else
            boot_mounts+=("$target")
        fi
    done <<< "$mounted_partitions"
    if (( ${#boot_mounts[@]} == 0 )); then
        if (( ${#loop_mounts[@]} > 0 )); then
            printf 'Ignoring loop-mounted system-boot image(s):\n' >&2
            printf '  %s\n' "${loop_mounts[@]}" >&2
            fail "Insert and mount the SD card. To edit an image file intentionally, pass its mountpoint explicitly."
        fi
        fail "No mounted system-boot partition found. Insert and mount the SD card, or pass its mountpoint."
    fi
    if (( ${#boot_mounts[@]} > 1 )); then
        printf 'Multiple system-boot partitions found:\n' >&2
        printf '  %b\n' "${boot_mounts[@]}" >&2
        fail "Pass the desired mountpoint as the argument."
    fi
    BOOT_PARTITION="${boot_mounts[0]}"
    [[ -d "$BOOT_PARTITION" ]] || fail "Detected mountpoint does not exist: $BOOT_PARTITION"
    BOOT_PARTITION="$(cd "$BOOT_PARTITION" && pwd)"
fi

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
