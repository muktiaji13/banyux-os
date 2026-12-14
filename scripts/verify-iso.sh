#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
MAX_GITHUB_BYTES=2147483648

if [ "$#" -lt 1 ]; then
  echo "Usage: $0 <path-to-iso>" >&2
  exit 1
fi

ISO_PATH="$1"
if [ ! -r "${ISO_PATH}" ]; then
  echo "ERROR: Cannot read ISO file: ${ISO_PATH}" >&2
  exit 1
fi

ISO_NAME="$(basename "${ISO_PATH}")"
ISO_SIZE="$(stat -c%s "${ISO_PATH}")"
ISO_GIB="$(python3 -c "print(f'{int(${ISO_SIZE}) / (1024**3):.4f}')")"

echo "ISO File : ${ISO_PATH}"
echo "Size     : ${ISO_SIZE} bytes (${ISO_GIB} GiB)"

if [ "${ISO_SIZE}" -ge "${MAX_GITHUB_BYTES}" ]; then
  echo "WARNING: File size >= 2.0 GiB (${MAX_GITHUB_BYTES} bytes); exceeds GitHub Releases single-asset limit." >&2
else
  HEADROOM="$((MAX_GITHUB_BYTES - ISO_SIZE))"
  echo "GitHub   : OK (under 2.0 GiB limit, ${HEADROOM} bytes remaining)"
fi

python3 - "${ISO_PATH}" <<'PY'
import sys

path = sys.argv[1]
with open(path, "rb") as f:
    mbr = f.read(512)
    if len(mbr) < 512 or mbr[510:512] != b"\x55\xaa":
        raise SystemExit("ERROR: Missing hybrid MBR boot signature 0x55aa at offset 510")
    f.seek(32769)
    pvd = f.read(5)
    if pvd != b"CD001":
        raise SystemExit(f"ERROR: Missing ISO9660 CD001 volume descriptor (got {pvd!r})")
print("Boot Sig : OK (Hybrid MBR 0x55aa + ISO9660 CD001)")
PY

CHECKSUM_DIR="${REPO_ROOT}/checksums"
EXPECTED_SHA=""
if [ -f "${CHECKSUM_DIR}/${ISO_NAME%.iso}.sha256" ]; then
  EXPECTED_SHA="$(awk '{print $1}' "${CHECKSUM_DIR}/${ISO_NAME%.iso}.sha256")"
elif [ -f "${ISO_PATH%.iso}.sha256" ]; then
  EXPECTED_SHA="$(awk '{print $1}' "${ISO_PATH%.iso}.sha256")"
fi

if [ -n "${EXPECTED_SHA}" ]; then
  ACTUAL_SHA="$(sha256sum "${ISO_PATH}" | awk '{print $1}')"
  if [ "${ACTUAL_SHA}" != "${EXPECTED_SHA}" ]; then
    echo "ERROR: SHA-256 mismatch!" >&2
    echo "  Expected: ${EXPECTED_SHA}" >&2
    echo "  Actual  : ${ACTUAL_SHA}" >&2
    exit 1
  fi
  echo "SHA-256  : OK (${ACTUAL_SHA})"
fi

echo "ISO verification passed."
