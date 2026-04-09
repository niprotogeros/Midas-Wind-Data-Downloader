# MIDAS Wind Downloader

MIDAS Wind Downloader is a desktop GUI for browsing MIDAS Open station metadata, authenticating with CEDA, and downloading multi-year wind datasets without working through the archive by hand.

## What it helps with

- Logging in with a CEDA token workflow
- Searching and selecting stations from metadata
- Scanning available years automatically
- Downloading yearly CSV files for a chosen date range
- Using an interactive map to find nearby or matching stations

## Quick start

1. Install Python 3.10 or later.
2. Install the project dependencies with `pip install -r requirements.txt`.
3. Launch the app with `python midas_wind_gui.py`.
4. Log in with your CEDA credentials or a manually generated token.
5. Reload stations, choose a station, set a year range, and start the download.

## Documentation map

- `Getting Started` covers local setup and launch options.
- `User Guide` walks through the full GUI workflow.
- `Data Access Reference` explains the endpoints, dataset profiles, and output structure.
- `Troubleshooting` covers the most common login, map, and metadata issues.

## Notes

You need a CEDA account with access to MIDAS Open. The tool stores only the saved username and token when you explicitly ask it to; passwords are never written to disk.
