#!/usr/bin/env bash
# Install Goose CLI v1.62.0 (aaif-goose/goose, Apache-2.0) into ~/.local/bin inside WSL Ubuntu.
# Pinned release, SHA-256 checked against the digest GitHub publishes for the asset.
set -euo pipefail
VERSION="v1.62.0"
ASSET="goose-x86_64-unknown-linux-gnu.tar.gz"
SHA256="816785d30921e8aa116e4492461f53af9d4e5719e769ffeb6e031c8bb78148e2"
work="$(mktemp -d /tmp/goose-dl.XXXXXX)"
cd "$work"
curl -fsSL -o "$ASSET" "https://github.com/aaif-goose/goose/releases/download/${VERSION}/${ASSET}"
echo "${SHA256}  ${ASSET}" | sha256sum -c -
mkdir extract
tar -xzf "$ASSET" -C extract
bin="$(find extract -type f -name goose -perm -u+x | head -n 1)"
if [ -z "$bin" ]; then echo "goose binary not found in archive"; find extract -maxdepth 3; exit 1; fi
mkdir -p "$HOME/.local/bin"
install -m 0755 "$bin" "$HOME/.local/bin/goose"
rm -rf "$work"
"$HOME/.local/bin/goose" --version
