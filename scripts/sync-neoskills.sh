#!/usr/bin/env bash
set -euo pipefail

REPO=/root/project/neoskills
DEST=/root/.hermes/skills

echo "==> git pull"
cd "$REPO" && git pull

echo "==> rsync skills/ -> $DEST/"
rsync -a --delete "$REPO/skills/" "$DEST/"

echo "==> uv sync for each skill"
for d in "$DEST"/*/; do
  if [ -f "$d/pyproject.toml" ]; then
    name=$(basename "$d")
    echo "    $name"
    (cd "$d" && uv sync --quiet)
  fi
done

echo "==> done. refresh Hermes UI or open a new session."
