#!/usr/bin/env bash
set -Eeuo pipefail

fail() {
    printf 'ERROR: %s\n' "$*" >&2
    exit 1
}

mac_file="/sys/class/net/eth0/address"
[[ -r "$mac_file" ]] || fail "Ethernet MAC address not found at $mac_file."

mac="$(tr -d ':' < "$mac_file")"
[[ "$mac" =~ ^[[:xdigit:]]{12}$ ]] || fail "Invalid Ethernet MAC address: $mac"

suffix="$(printf '%s' "${mac:6:6}" | tr '[:upper:]' '[:lower:]')"
hostname="myagv-$suffix"
hostnamectl set-hostname "$hostname"
printf 'Set hostname to %s\n' "$hostname"
