# MIDAS Wind Downloader (GUI)

A Python (Tkinter) desktop tool to authenticate with CEDA and download
multi-year wind data from MIDAS Open.

## Features

- Default dataset: Hourly weather observations
- Optional dataset: Mean wind observations
- Optional data state: Latest/QC (qc-version-1)
- Station search and selection from MIDAS metadata
- Auto-detects available years per station
- Download a year range or quick ranges (last 10 / 15 / 30 years)
- Interactive map for finding the nearest stations to a clicked location

## Requirements

- Windows is the easiest platform to use because this repo includes a launcher
  and shortcut creator
- macOS and Linux can run the app manually with Python
- Python 3.10+
- A CEDA account with access to MIDAS Open

## Quick Start

### Option 1: Recommended on Windows

1. Download this repository as a ZIP file, or clone it if you prefer.
2. Extract it to a normal folder where you have write access, for example inside
   `Documents` or another folder in your user profile.
3. Open the `windows/` folder.
4. Run `Create_MidasWindDownloader_Shortcut.vbs` once to create a Desktop
   shortcut.
5. Launch the tool using the new Desktop shortcut.

On first launch, the shortcut runs `windows/launch_midas_wind_downloader.bat`.
That script creates a local virtual environment in the repo folder, installs
the required packages, and then launches the GUI. Later launches reuse the same
environment unless dependencies need to be installed again.

If the in-app Login button fails due to a temporary CEDA server error, you can
generate a token manually at https://services.ceda.ac.uk/account/token/ and
paste it into the "Or paste token" field.

You can also click **Open token page** in the app to open that URL directly.

## Saving Login Details

Use **Save token** to store your username and/or token locally so you can
reload them later with **Load saved**. Passwords are never stored. Saved
details are written to `~/.midas_wind_downloader.json` only when you choose to
save them.

### Option 2: Run directly with pip

```bash
# Install dependencies
pip install -r requirements.txt

# Run the application
python midas_wind_gui.py
```

### Option 3: Using a virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt

python midas_wind_gui.py
```

## Quick Smoke Check

```bash
python midas_wind_gui.py
```

## Map View

The GUI includes an embedded map powered by TkinterMapView, and it loads when
the app starts.

After you log in and reload station metadata, click a point on the map to show
up to 10 nearest stations with coordinates. Hover a marker to see station
details and click a marker to select it in the main UI. Use **Clear map
selection** to clear the clicked reference point and nearest-station results.

If the metadata provides only eastings/northings, the tool converts them to
latitude/longitude with `pyproj` so markers can still be shown.

Map troubleshooting:
- If the map pane is blank, reinstall dependencies with
  `pip install -r requirements.txt`.
- If no markers appear, confirm the metadata contains latitude/longitude or
  convertible easting/northing fields.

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

Contributor notes are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Notes

- Dataset versions are entered as 6 digits such as `202507`. The current app
  default is `202507`, but you can change it in the GUI.
- `RAW` is typically stored under `qc-version-0`.
- `Latest/QC` is typically stored under `qc-version-1`.
- If the requested QC folder is not present for a station, the year scan can
  fall back to `qc-version-1`. The UI shows the QC folder actually used.

## Project Structure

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
