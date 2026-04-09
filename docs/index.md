# MIDAS Wind Downloader

MIDAS Wind Downloader is a desktop GUI for browsing MIDAS Open station
metadata, authenticating with CEDA, and downloading multi-year wind datasets
without navigating the archive manually.

## What It Helps With

- Logging in with a CEDA token workflow
- Searching and selecting stations from metadata
- Scanning available years automatically
- Downloading yearly CSV files for a chosen date range
- Using a map to find the nearest stations to a clicked location

## Quick Start

Recommended on Windows:

1. Download this repository and extract it to a folder where you have write
   access.
2. Open the `windows/` folder and run `Create_MidasWindDownloader_Shortcut.vbs`.
3. Launch the new Desktop shortcut.
4. On first launch, let the batch file create the virtual environment and
   install the required packages.
5. Log in with your CEDA credentials or a manually generated token.
6. Reload stations, choose a station, set a year range, and start the download.

For manual installation on any platform, see `Getting Started`.

## Documentation Map

- `Getting Started` covers setup and launch options.
- `User Guide` walks through the full GUI workflow.
- `Data Access Reference` explains the endpoints, dataset profiles, and output
  layout.
- `Troubleshooting` covers the most common login, map, and metadata issues.

## Notes

You need a CEDA account with access to MIDAS Open. The tool stores only the
username and token you explicitly choose to save. Passwords are never written
to disk.
