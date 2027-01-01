#!/bin/bash
# Exercise the exact image packaging and font checks without compressing an ISO.
set -Eeuo pipefail
exec /bin/bash /mnt/source/build/assemble.sh --package-only
