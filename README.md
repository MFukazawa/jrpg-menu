# jrpg-menu

A Final Fantasy VI–style layout for Herdr: blue gradient windows, a party sidebar where each agent is a character sprite (walking while it works, victory pose when done, KO'd when blocked), boss sprites on the tabs, and menu sounds.

![jrpg-menu running in Herdr](screenshot.png)

## Install

```sh
python3 tools/build.py         # sounds, cursor, fallback sprites
python3 tools/sheets.py        # character sprites from sheets/
python3 tools/bosses.py        # boss sprites from bosses/
tools/install.sh --keys --sounds
herdr-app do layout.switch '{"name":"jrpg-menu"}'
```

- `ctrl-shift-m` opens the full menu, `ctrl-shift-b` toggles the party sidebar.
- Right-click a tab or party member to pull it into a split; right-click a member already in this tab to send it back to its own tab (Shift: split below).
- Drop WAVs named `move`, `confirm`, `cancel`, `error`, `open` or `done` in `sounds/` to replace the synthesized ones.

Sprite sheets, boss sheets and supplied sounds are from Final Fantasy VI (© Square Enix) and are here for personal use only.
