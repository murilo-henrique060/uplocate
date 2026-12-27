# UPlocate

A fast file and folder search extension for [Ulauncher](https://ulauncher.io/) powered by `plocate`.

## Features

- **Two-pass parallel search**: Queries `plocate` in parallel for visible entries inside your home directory and entries across the rest of the filesystem, keeping item loads bounded for fast response times.
- **Smart ranking**: Prioritizes visible home-directory results, exact/stem/prefix/suffix filename matches, and shallower paths.
- **Desktop theme icons**: Resolves folder and MIME-type icons from your active desktop icon theme (following `index.theme` inheritance and sizes using only the Python standard library), falling back to `images/folder.png` and `images/file.png`.
- **Item action menu**: Selecting a result opens an action list:
  - **Open on file explorer**
  - **Open with default application** *(files only)*
  - **Copy path**
- **Recent history**: Displays recently selected files and folders when no search query is entered, persisted locally in `data/history.json` with bounded storage (up to 50 items) and automatic pruning of missing paths.

## Requirements

- [Ulauncher](https://ulauncher.io/) (Extension API v2)
- Python 3
- `plocate` installed and indexed (`sudo updatedb`)

## Preferences

| Setting | ID | Default | Description |
| --- | --- | --- | --- |
| Keyword | `uplocate_kw` | `up` | Trigger keyword in Ulauncher |
| Items to show | `uplocate_norows` | `10` | Maximum number of rows returned |
| Items loaded on search | `uplocate_nload` | `100` | Maximum number of candidate items loaded from `plocate` |

## Project Structure

- `main.py` — Ulauncher extension entrypoint and event listeners (`KeywordQueryEvent`, `ItemEnterEvent`)
- `engines/search_engine.py` — Parallel `plocate` search and ranking
- `engines/icons_engine.py` — Stdlib desktop icon theme resolver
- `engines/history_engine.py` — Bounded local history storage (`data/history.json`)
- `engines/preferences_engine.py` — Live preferences management
- `engines/validation_engine.py` — Input preference validators
- `images/` — Extension and fallback icons
- `data/` — Runtime extension data (`history.json`)
