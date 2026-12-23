#!/usr/bin/env bash
# Make one package of the extension for each platform, and check the six packages.
# Run `npm ci --ignore-scripts` first. Go builds the harness programs.
#
#   bash scripts/package.sh
#
# The packages are in build/packages/, and their harness programs are in build/programs/.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

rm -rf build
bash ../../harness/build-programs.sh build/programs
mkdir build/packages

# vsce packs this folder, so the six packages use bin/ one after the other.
trap 'rm -rf bin LICENSE' EXIT
cp ../../../LICENSE LICENSE
for target in linux-x64 linux-arm64 darwin-x64 darwin-arm64 win32-x64 win32-arm64; do
  rm -rf bin
  cp -R "build/programs/$target" bin
  node_modules/.bin/vsce package --target "$target" --out build/packages
done

bash scripts/check-packages.sh
