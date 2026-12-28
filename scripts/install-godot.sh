#!/bin/sh
set -eu
[ "$(uname -sm)" = "Linux x86_64" ] || { echo "This installer requires Linux x86_64" >&2; exit 1; }
dest=${1:-/usr/local/bin}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
name=Godot_v4.8-stable_linux.x86_64
curl --fail --silent --show-error --location --retry 3 "https://github.com/godotengine/godot/releases/download/4.8-stable/$name.zip" -o "$tmp/godot.zip"
echo "3b56f9fe8f0ea24c9af9ed820d6f7897664aef4aa0fba5fa8cfc2ed6022782bba1a7a1ca69b940e680b0e942b3e154c651db1609c9eb9c96f31f2fad8352193b  $tmp/godot.zip" | sha512sum -c -
unzip -q "$tmp/godot.zip" "$name" -d "$tmp"
install -D -m 755 "$tmp/$name" "$dest/godot"
"$dest/godot" --version
