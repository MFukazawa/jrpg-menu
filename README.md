# jrpg-menu

A Final Fantasy VI–style layout for Herdr: blue gradient windows, a party sidebar where each agent is a character sprite (walking while it works, victory pose when done, KO'd when blocked), boss sprites on the tabs, and menu sounds.

![jrpg-menu running in Herdr](screenshot.png)

## What it shows

Each Claude Code agent gets a random party member for its session, with its name, model and an FFVI stat block (hover any label for what it means):

- **LV**: 1 + times the session's context was compacted
- **HP**: context left / context window, in thousands of tokens. Below 1/8 the name turns yellow and the sprite kneels
- **ST**: status and time since it changed

Status ailments:

| Ailment | When | Shows |
| --- | --- | --- |
| Sleep | idle or done for 30+ minutes | Zzz over the head |
| Slow | one turn running for 10+ minutes | walk cycle at a third of the speed |
| Poison | CI failing on the PR for the session's git branch | rising bubbles, green name, PR in the name's tooltip |
| Confuse | 3+ of the last 8 tool calls failed | green ring over the head |

The summary window has **Time**, **Steps** (turns across the party) and **GP** (today's spend at API prices in US dollars, across every Claude session on this machine).

Commands: **Reviews** and **My Work** open PR panels (needs `gh`); **Tent** sends `/compact` to the chosen agent, which sleeps in a tent until the compaction lands. Herdr plays a done sound when an agent finishes and a blocked sound when it needs you.

## Art

No game art is included. Without it you get synthesized sounds, a drawn hand cursor and placeholder party sprites. For the full look, download sheets from [The Spriters Resource](https://www.spriters-resource.com/snes/ff6/) yourself (personal, non-commercial use under [their terms](https://www.spriters-resource.com/page/tou/)):

- `sheets/`: up to six character sheets, e.g. [Celes](https://www.spriters-resource.com/snes/ff6/asset/5830/), [Edgar](https://www.spriters-resource.com/snes/ff6/asset/5844/), [Locke](https://www.spriters-resource.com/snes/ff6/asset/6666/), [Mog](https://www.spriters-resource.com/snes/ff6/asset/6680/), [Setzer](https://www.spriters-resource.com/snes/ff6/asset/6700/), [Kappa / Imp](https://www.spriters-resource.com/snes/ff6/asset/6654/)
- `sheets/` also takes the [Status Effects](https://www.spriters-resource.com/snes/ff6/) sheet (file name containing `Status Effects`) for the Sleep, Poison and Confuse animations; without it Sleep still shows in ST and Poison in the name color, but Confuse shows nothing
- `bosses/`: [Bosses (World of Balance)](https://www.spriters-resource.com/snes/ff6/asset/54612/) by Mister Ton and [Bosses (World of Ruin)](https://www.spriters-resource.com/snes/ff6/asset/26542/) by SmithyGCN
- `cursor.*` in the repo root: any image of a hand cursor
- `sounds/`: audio files named `move`, `confirm`, `cancel`, `error`, `open`, `done` or `blocked` (any format ffmpeg reads) replace the synthesized ones

## Install

```sh
python3 tools/build.py         # sounds, cursor, fallback sprites
python3 tools/sheets.py        # optional: character sprites from sheets/
python3 tools/bosses.py        # optional: boss sprites from bosses/
tools/install.sh --keys --sounds
herdr-app do layout.switch '{"name":"jrpg-menu"}'
```

- `ctrl-shift-m` opens the full menu, `ctrl-shift-b` toggles the party sidebar.
- Right-click a tab or party member to pull it into a split; right-click a member already in this tab to send it back to its own tab (Shift: split below).

Final Fantasy VI and its art are © Square Enix. This project is unaffiliated and ships none of it; the screenshot shows the layout with sheets supplied locally.
