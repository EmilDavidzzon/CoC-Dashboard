# CoC-Dashboard

A Clash of Clans progress dashboard for Kungen_Emil (#LVVG028Q). It shows how maxed and how rushed each upgrade track is, ranks every unfinished upgrade by value per lab/builder time, works out the time and resources left to max at your Town Hall, plans building and defense upgrades from the in-game export, and logs every level-up.

A GitHub Action pulls the player from the official Clash of Clans API every 30 minutes. When something changed it rebuilds the files in `data/` and commits them; otherwise it does nothing, apart from one snapshot every 12 hours. GitHub Pages serves `index.html`.

## How it fits together

| File | What it does |
| --- | --- |
| `index.html` | The whole page. The scoring algorithm is the `dash.calc('scored', ...)` block near the bottom. |
| `scripts/build_coc.py` | Turns one API response into `data/*.json`, appends a snapshot to `data/history.json` and logs level-ups to `data/events.json`. |
| `scripts/build_gamedata.py` | Writes `data/gamedata.json` (costs, times, Town Hall caps) from two open-source npm packages: clashofclans.js for units and clash-of-clans-data for buildings. |
| `.github/workflows/update.yml` | Runs the fetch and build every 30 minutes and on demand. |
| `data/` | The current data and the snapshot history. Written by the Action. |

## Setup

1. **API key.** At [developer.clashofclans.com](https://developer.clashofclans.com) create a new key with allowed IP `45.79.218.79`. That is the RoyaleAPI proxy, which lets GitHub's servers (whose IPs keep changing) reach the API.
2. **Secret.** Repo Settings → Secrets and variables → Actions → New repository secret. Name `COC_API_KEY`, value the key.
3. **Pages.** Settings → Pages → Build and deployment → Deploy from a branch → `main` / root.
4. **First run.** Actions tab → "Update Clash of Clans data" → Run workflow. If it goes green, the page updates within a minute or two.

## Changing things

- **Schedule:** edit the `cron` line in `update.yml` (UTC). GitHub's minimum is every 5 minutes.
- **Player:** add an Actions variable `PLAYER_TAG` (Settings → Secrets and variables → Actions → Variables).
- **Priorities:** the default lists and weights are at the top of the `scored` calc in `index.html`. The army presets are in `window.coc.ARMIES`, building weights in `BWEIGHT`.
- **Armies and the building planner** are saved in your browser (localStorage), not in the repo, so each device keeps its own.
- **New units:** if Supercell adds a pet, siege machine or super troop, add its name to the sets at the top of `build_coc.py`, or it will be counted as a regular troop.

## Limits

The API has no building or wall levels, so the building planner needs the in-game Data Export pasted on the page. At the time of writing the open building data stops at TH18, so TH19 building levels are not ranked yet; this fills in automatically when the package is updated. Unit data includes TH19. The ore conversion used for equipment (shiny/1000 + glowy/100 + starry/20) is a rough estimate.

Not affiliated with or endorsed by Supercell.
