#!/usr/bin/env bash

set -e

cd "$(dirname "$0")/.."

if [ -f .env ]; then
    set -a
    source .env
    set +a
fi

VM_NAME="${ASTERISK_VM_NAME:-asterisk-vm}"

multipass start "$VM_NAME"

multipass exec "$VM_NAME" -- \
    sudo systemctl start asterisk

multipass exec "$VM_NAME" -- \
    sudo asterisk -rx "core show version"

multipass exec "$VM_NAME" -- \
    hostname -I
