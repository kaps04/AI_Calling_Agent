#!/usr/bin/env bash

set -e

cd "$(dirname "$0")/.."

if [ -f .env ]; then
    set -a
    source .env
    set +a
fi

VM_HOST="${ASTERISK_HOST:-192.168.252.2}"

exec ssh \
    -i "$HOME/.ssh/asterisk_vm" \
    -N \
    -o ExitOnForwardFailure=yes \
    -o ServerAliveInterval=30 \
    -R 8000:127.0.0.1:8000 \
    "ubuntu@$VM_HOST"
