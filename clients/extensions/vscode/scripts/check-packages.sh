#!/usr/bin/env bash
# Check the six packages that scripts/package.sh made: the platform, the harness program, the licence and the files.
#
#   bash scripts/check-packages.sh
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

fail() {
  printf 'FAIL: %s\n' "$*" >&2
  exit 1
}

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

for target in linux-x64 linux-arm64 darwin-x64 darwin-arm64 win32-x64 win32-arm64; do
  program=atlas-harness
  if [[ "$target" == win32-* ]]; then
    program=atlas-harness.exe
  fi
  unzip -q build/packages/atlas-vscode-"$target"-*.vsix -d "$work/$target" || fail "$target: no package that unzip can read"
  extension=$work/$target/extension

  grep -q " TargetPlatform=\"$target\"" "$work/$target/extension.vsixmanifest" || fail "$target: the manifest names a different platform"

  # The full list of the files, so a test, a source or node_modules cannot come in.
  files=$(cd "$extension" && find . -type f ! -path './media/*' | LC_ALL=C sort | tr '\n' ' ')
  [[ "$files" == "./LICENSE.txt ./bin/$program ./dist/extension.js ./package.json ./readme.md " ]] || fail "$target: wrong files: $files"

  cmp "build/programs/$target/$program" "$extension/bin/$program" || fail "$target: the harness program is not the program of this platform"
  # unzip restores the mode that the package names.
  [[ -x "$extension/bin/$program" ]] || fail "$target: the harness program is not executable"
  cmp ../../../LICENSE "$extension/LICENSE.txt" || fail "$target: the licence is not the text of LICENSE"

  printf 'checked %s: %s\n' "$target" "$(shasum -a 256 <"$extension/bin/$program")"
done
