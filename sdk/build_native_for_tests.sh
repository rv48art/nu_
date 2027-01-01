#!/bin/sh
set -eu
cd "$(dirname "$0")"
${CC:-cc} -O2 native.c -o native -lcrypto -lz -lm
