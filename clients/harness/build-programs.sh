#!/usr/bin/env bash
# Build the harness program for the six platforms of the editor extensions, and print the SHA-256 of each program.
#
#   bash clients/harness/build-programs.sh <folder>
#
# The program of a platform is <folder>/<target>/atlas-harness, with .exe for Windows.
# The target is the name that VS Code gives to the platform.
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "usage: build-programs.sh <folder>" >&2
  exit 2
fi
mkdir -p "$1"
folder=$(cd "$1" && pwd)
cd "$(dirname "${BASH_SOURCE[0]}")"

# macOS has shasum, and Git for Windows has sha256sum.
checksum=(sha256sum)
command -v sha256sum >/dev/null || checksum=(shasum -a 256)

# build <target> <GOOS> <GOARCH> <file name>
build() {
  CGO_ENABLED=0 GOOS=$2 GOARCH=$3 go build -trimpath -buildvcs=false -ldflags='-s -w' -o "$folder/$1/$4" .
  (cd "$folder" && "${checksum[@]}" "$1/$4")
}

build linux-x64 linux amd64 atlas-harness
build linux-arm64 linux arm64 atlas-harness
build darwin-x64 darwin amd64 atlas-harness
build darwin-arm64 darwin arm64 atlas-harness
build win32-x64 windows amd64 atlas-harness.exe
build win32-arm64 windows arm64 atlas-harness.exe
