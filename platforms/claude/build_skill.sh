#!/usr/bin/env bash
# Package the system as a Claude skill: dist/sota-review.skill (a zip with SKILL.md at the top).
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
out="$root/dist/sota-review"
rm -rf "$out" "$root/dist/sota-review.skill"
mkdir -p "$out"
cp "$root/platforms/claude/SKILL.md" "$out/SKILL.md"
cp -r "$root/agents" "$root/scripts" "$root/templates" "$root/data" "$root/downloader" "$out/"
mkdir -p "$out/docs"
cp "$root/docs/requirements.md" "$root/docs/data_formats.md" "$out/docs/"
cp "$root/requirements.txt" "$out/"
find "$out" -name "__pycache__" -prune -exec rm -rf {} +
(cd "$root/dist" && zip -qr sota-review.skill sota-review)
echo "$root/dist/sota-review.skill"
