# MIDAS Wind Downloader User Guide

## Overview

MIDAS Wind Downloader is a desktop GUI tool that authenticates with CEDA and
downloads multi-year wind datasets from the MIDAS Open archive. It is built with
Python and Tkinter and is intended for researchers and analysts who want a
guided workflow for pulling station data by year range.

The application supports:
- Hourly weather observations (default)
- Mean wind observations (optional)
- RAW data (qc-version-0)
- Latest/QC data (qc-version-1)

## Typical Use Cases

- Download historical hourly wind observations for a single station.
- Compare RAW versus QC data for the same station and years.
- Pull long time-series for a site and store yearly CSV files locally.
- Quickly fetch the last 10, 15, or 30 years of data for a station.

## Requirements

- Python 3.10+
- A CEDA account with access to MIDAS Open
- Internet access to the CEDA services

## Installation

Recommended on Windows:

1. Download this repository and extract it to a folder where you have write
   access.
2. Open `windows/` and run `Create_MidasWindDownloader_Shortcut.vbs`.
3. Launch the Desktop shortcut that it creates.
4. On first launch, wait while the launcher creates the local virtual
   environment and installs dependencies.

Manual install:

```bash
pip install -r requirements.txt
```

Optional (recommended) virtual environment:

```bash
python -m venv venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
```

## Run the Application

```bash
python midas_wind_gui.py
```

## GUI Workflow

The UI is organized into five main steps.

### 1) Authenticate (CEDA Token API)

- Enter your CEDA username and password.
- Click Login to request a short-lived token from the CEDA Token API.
- Status will update to confirm login.

If login fails:
- Verify credentials and dataset access.
- Ensure internet access to https://services.ceda.ac.uk.

If Login fails with a server error (e.g. HTTP 500), you can generate a token
manually at https://services.ceda.ac.uk/account/token/ and paste it into the
"Or paste token" field, then click Use token.

You can also click Open token page to open the token generator in your browser.

Save/load details:
- Click Save token to store your username and/or token locally.
- Click Load saved to restore them later.
- Passwords are never stored.
- Saved data is written to `~/.midas_wind_downloader.json` only when you choose
  to save it.

### 2) Dataset + Data State

- Dataset version (YYYYMM): a 6-digit value such as `202507`.
- Dataset:
  - Hourly weather obs (default)
  - Mean wind obs
- Data state:
  - RAW (qc-version-0)
  - Latest/QC (qc-version-1)

Hover the small "i" icon next to the QC options for a brief explanation.
Hover the "i" icon next to the map note for a quick reminder on how to use the
map.

Click Reload stations after changing dataset version or dataset type.

### 3) Station Selection

- Use the search box to filter stations by ID, name, or county.
- Select a station from the dropdown.
- The app will scan available years in the background.
- The interactive map loads when the app starts. Markers are only shown after
  station metadata is loaded and you click a point on the map.

Station labels are formatted as:

```
<5-digit src_id> | <station name> | <county> (<start>-<end>)
```

### 4) Years

- After scanning, the app shows the available year range and count.
- Set start and end year manually.
- Use the quick options: Last 10 / 15 / 30 years.

### 5) Download

- Click Download selected years...
- Choose an output folder.
- The app downloads yearly CSV files for the selected range.
- Progress and log messages appear in the UI.

## How the MIDAS Data Access Works

The tool interacts with three CEDA endpoints:

- Token API (authentication)
  - https://services.ceda.ac.uk/api/token/create/
- Directory listings (public JSON)
  - https://data.ceda.ac.uk + archive path + /?json=
- Data downloads (authenticated)
  - https://dap.ceda.ac.uk + archive path + ?download=1

Directory inspection uses the public JSON listing endpoint. Station metadata CSV
downloads and yearly data downloads use the authenticated DAP endpoint.

### Dataset Profiles

The tool uses dataset profiles to locate data and metadata.

- Hourly weather obs
  - Dataset dir: /badc/ukmo-midas-open/data/uk-hourly-weather-obs
  - Metadata: midas-open_uk-hourly-weather-obs_dv-{dv}_station-metadata.csv

- Mean wind obs
  - Dataset dir: /badc/ukmo-midas-open/data/uk-mean-wind-obs
  - Metadata: midas-open_uk-mean-wind-obs_dv-{dv}_station-metadata.csv

The metadata CSV is downloaded via the authenticated DAP endpoint and parsed to
build the station list.

## Weather Station Selection Logic

When you select a station:

1. The app lists the county directory in the dataset version.
2. It finds a station directory whose name starts with the station src_id.
3. It finds the QC subdirectory (qc-version-0 or qc-version-1).
4. It lists all CSV files and extracts years from filenames.

If the requested QC directory is missing for a station, the scan falls back to
`qc-version-1` when available. The `Available years` status text shows which QC
folder was actually used.

### Station Directory Matching

The tool matches station directories by ID using patterns like:

- 00708_heathrow
- 00708-heathrow

If a direct match is not found, it falls back to prefix matching using the
5-digit src_id.

## Outputs

Downloads are written to a subfolder under your chosen directory.

Output folder format:

```
<dataset_version>_<dataset_name>_<src_id>_<station_name>
```

Example:

```
202507_Hourly_weather_obs_00708_Heathrow
```

Each selected year is downloaded as a CSV file. Filenames are taken from the
CEDA archive.

Example output structure:

```
C:\Downloads\202507_Hourly_weather_obs_00708_Heathrow\
  |-- midas-open_uk-hourly-weather-obs_dv-202507_00708_2020.csv
  |-- midas-open_uk-hourly-weather-obs_dv-202507_00708_2021.csv
  |-- ...
```

## Logging and Progress

- The progress bar increments per file downloaded.
- The log pane shows a per-file download line:

```
[3/10] 2020 -> midas-open_uk-hourly-weather-obs_dv-202507_00708_2020.csv
```

- Status line shows current bytes downloaded.

## Map View

The embedded map uses TkinterMapView and works with stations that have latitude
and longitude values, or metadata that can be converted from easting/northing.

After station metadata is loaded, click a point on the map to show up to 10
nearest stations with coordinates. Hover a marker for details and click it to
select that station in the main UI.

Use `Clear map selection` to remove the clicked reference point and nearest
station results.

Tooltip details:
- Station name
- Station ID
- County
- Year range (if available)

Map troubleshooting:
- If the map pane is blank, reinstall requirements: pip install -r requirements.txt.
- If no markers appear, confirm the station metadata contains latitude and
  longitude columns (or update LATITUDE_COLS / LONGITUDE_COLS).

Map FAQ:
- Q: Why do I not see markers immediately when the app opens?
  A: The map loads immediately, but markers appear only after station metadata
  is loaded and you click a point to request the nearest stations.
- Q: Why does the map not load? A: Confirm `tkintermapview` is installed.
- Q: Can I change the marker style? A: Yes, in `station_map.py`.

## Security Notes

- Credentials are only used to request a short-lived token.
- Tokens remain in memory unless you explicitly click `Save token`.
- If you click `Save token`, the saved username/token are written to
  `~/.midas_wind_downloader.json`.
- Downloads use HTTPS and CEDA authentication.
