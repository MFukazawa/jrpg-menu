#!/bin/sh
set -eu

usage() {
  echo "usage: tools/hero.sh SLOT(0-5) stand.png up.png ko.png [KEY_COLOR like 0x00ff00]" >&2
  exit 2
}
[ $# -ge 4 ] || usage
case "$1" in [0-5]) ;; *) usage ;; esac

ART=$(cd "$(dirname "$0")/.." && pwd)/mods/jrpg-menu/art
SLOT=$1
KEY=${5:-}
FILTER="scale=iw*6:ih*6:flags=neighbor,pad=144:144:(ow-iw)/2:oh-ih:color=0x00000000"
[ -z "$KEY" ] || FILTER="colorkey=$KEY:0.01:0,$FILTER"

i=2
for pose in stand up ko; do
  eval "src=\${$i}"
  ffmpeg -y -loglevel error -i "$src" -vf "format=rgba,$FILTER" "$ART/hero-$SLOT-$pose.png"
  i=$((i + 1))
done
touch "$ART/hero-$SLOT.custom"
echo "slot $SLOT replaced; run tools/install.sh"
