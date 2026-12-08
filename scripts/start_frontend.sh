#!/usr/bin/env bash

set -e

cd "$(dirname "$0")/.."

exec npm --prefix frontend run dev
