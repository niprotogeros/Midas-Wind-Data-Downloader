# MIDAS Wind Downloader (GUI)

A Python (Tkinter) desktop tool to authenticate with CEDA and download
multi-year wind data from MIDAS Open.

## Features

- Default dataset: Hourly weather observations (RAW, qc-version-0)
- Optional dataset: Mean wind observations
- Optional data state: Latest/QC (qc-version-1)
- Station search and selection from MIDAS metadata
- Auto-detects available years per station
- Download a year range or quick ranges (last 10 / 15 / 30 years)
- Embedded interactive station map with hover details and click-to-select

## Requirements

- Windows / macOS / Linux
- Python 3.10+
- A CEDA account with access to MIDAS Open

## Quick Start

### Option 1: Run directly with pip

```bash
# Install dependencies
pip install -r requirements.txt

# Run the application
python midas_wind_gui.py
```

If the in-app Login button fails due to a temporary CEDA server error, you can
generate a token manually at https://services.ceda.ac.uk/account/token/ and
paste it into the "Or paste token" field.

You can also click **Open token page** in the app to open that URL directly.

## Saving login details

Use **Save token** to store your username and/or token locally so you can reload
them later with **Load saved**. Passwords are never stored. The data is written
to `~/.midas_wind_downloader.json` on your machine.

### Option 2: Windows one-click launcher

Inside the `windows/` folder:

- `launch_midas_wind_downloader.bat` creates/uses a local venv, installs
  requirements (first run), and launches the GUI.
- `Create_MidasWindDownloader_Shortcut.vbs` creates a Desktop shortcut.

### Option 3: Using a virtual environment (recommended)

```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (macOS/Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the application
python midas_wind_gui.py
```

## Quick Smoke Check

Run the app to confirm the GUI opens without errors:

```bash
python midas_wind_gui.py
```

## Map View

The GUI embeds an interactive station map (TkinterMapView) alongside the
station controls. Hover a marker to see station details and click a marker to
select it in the main UI. Use the **Open map...** button in the Station
Selection section of the GUI. You can open the map before logging in; station
markers appear after you log in and reload stations.

By default the map displays up to 10 stations with coordinates to keep the view
responsive. The status line in the map panel shows how many markers are loaded.
Use the station search box to filter the markers shown on the map (for example,
type a station name or ID, and the map will focus on matching stations).

You can also click anywhere on the map to show the 10 nearest stations to that
point. Use **Clear map selection** to return to the search-based view.

Hover the small "i" icon next to the QC options for a brief explanation of
qc-version-0 vs qc-version-1.

Hover the "i" icon next to **Open map...** for a quick reminder on how to use
the map selection.

If the metadata provides only eastings/northings, the tool converts them to
latitude/longitude (via `pyproj`) so markers can still be shown.

Troubleshooting:
- If the map pane is blank, reinstall requirements: `pip install -r requirements.txt`.
- If no markers appear, confirm the station metadata contains `latitude` and
  `longitude` columns (or update `LATITUDE_COLS` / `LONGITUDE_COLS`).

Map FAQ:
- Q: Why don't I see any markers? A: The metadata likely has no lat/lon fields.
- Q: Why does the map not load? A: Confirm `tkintermapview` is installed.
- Q: Can I change the marker style? A: Customize it in `station_map.py`.

## Running Tests

```bash
python -m pytest test_midas_wind.py -v
```

## Development

```bash
pip install -e ".[dev]"
python -m pyflakes midas_wind_gui.py
python -m mypy midas_wind_gui.py
```

## Notes

- MIDAS Open is released in dataset versions like `202507`.
- "RAW" is typically stored under `qc-version-0` and "Latest/QC" under
  `qc-version-1`.

## Project structure

```
.
├─ midas_wind_gui.py
├─ station_map.py
├─ test_midas_wind.py
├─ requirements.txt
├─ pyproject.toml
├─ windows/
│  ├─ launch_midas_wind_downloader.bat
│  ├─ Create_MidasWindDownloader_Shortcut.vbs
│  └─ MidasWindDownloader.ico
├─ assets/
│  └─ icon_source.png
└─ docs/
   └─ USER_GUIDE.md
```

## License

MIT
