# Data Access Reference

## CEDA Endpoints Used by the App

- Token API: `https://services.ceda.ac.uk/api/token/create/`
- Directory listings: `https://data.ceda.ac.uk/.../?json=`
- Authenticated downloads: `https://dap.ceda.ac.uk/.../?download=1`

The app uses the public JSON listing endpoint to inspect archive directories.
It uses the authenticated DAP endpoint to download station metadata CSV files
and yearly data files.

## Dataset Profiles

The current GUI is built around two MIDAS Open dataset families:

- Hourly weather observations
- Mean wind observations

Each dataset is requested for a 6-digit dataset version such as `202507`, and
each download is taken from one of two quality-control states:

- `qc-version-0` for RAW data
- `qc-version-1` for latest or QC data

## Station Discovery

After login, the tool downloads station metadata, builds the station list, and
lets you filter by station ID, station name, or county. When a station is
selected, the tool scans the archive to find matching yearly CSV files.

Station directory matching supports names such as:

- `00708_heathrow`
- `00708-heathrow`

If no exact match is found, the app falls back to matching on the five-digit
station ID prefix.

If the requested QC directory is missing for a station, the scan falls back to
`qc-version-1` when that directory exists.

## Output Layout

Downloads are written into a station-specific folder under the directory you
choose. A typical output path looks like this:

```text
202507_Hourly_weather_obs_00708_Heathrow
```

Within that folder, the app saves the yearly CSV files from the CEDA archive
unchanged.
