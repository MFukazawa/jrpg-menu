#!/bin/sh
set -eu

REPO=$(cd "$(dirname "$0")/.." && pwd)
DEST=${HERDR_APP_HOME:-"$HOME/.config/herdr-app"}

[ -d "$DEST" ] || { echo "Herdr home not found: $DEST" >&2; exit 1; }
mkdir -p "$DEST/mods" "$DEST/layouts" "$DEST/themes"
rsync -a --delete --exclude '.DS_Store' "$REPO/mods/jrpg-menu/" "$DEST/mods/jrpg-menu/"
rsync -a "$REPO/layouts/jrpg-menu.json" "$REPO/layouts/jrpg-menu.svg" "$DEST/layouts/"
rsync -a "$REPO/themes/jrpg-menu.json" "$DEST/themes/"

for arg in "$@"; do
  case "$arg" in
    --keys)
      python3 "$REPO/tools/merge.py" keys "$REPO/keys.json" "$DEST/keys.json"
      echo "keys merged into $DEST/keys.json"
      ;;
    --sounds)
      python3 "$REPO/tools/merge.py" sounds "$DEST/settings.json"
      echo "Herdr's agent-finished and agent-blocked sounds set to mods/jrpg-menu/sfx/{done,blocked}.mp3"
      ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

echo "installed in $DEST"
echo "next: herdr-app do layout.switch '{\"name\":\"jrpg-menu\"}'"
