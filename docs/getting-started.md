# Getting Started

## Requirements

- Python 3.10 or later
- A CEDA account with MIDAS Open access
- Internet access to the CEDA services

## Option 1: Recommended on Windows

1. Download this repository as a ZIP file, or clone it.
2. Extract it to a normal user-writable folder such as `Documents`.
3. Open the `windows/` folder.
4. Run `Create_MidasWindDownloader_Shortcut.vbs` to create a Desktop shortcut.
5. Start the application from that shortcut.

On first launch, the shortcut runs `launch_midas_wind_downloader.bat`. That
script creates a local virtual environment in the repo folder, installs the
required packages, and launches the GUI. The first launch can take a little
longer because of the environment setup.

## Option 2: Manual install

```bash
pip install -r requirements.txt
```

Optional virtual environment:

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

On macOS or Linux, activate with:

```bash
source venv/bin/activate
```

## Launch

Run the GUI directly:

```bash
python midas_wind_gui.py
```

## Windows Launcher Files

The `windows/` folder includes:

- `Create_MidasWindDownloader_Shortcut.vbs` to create a Desktop shortcut
- `launch_midas_wind_downloader.bat` to create or reuse the local environment
  and launch the GUI

## Quick Smoke Test

You can verify the app starts cleanly with:

```bash
python midas_wind_gui.py
```

If you are working on the codebase, tests can be run with:

```bash
python -m pytest test_midas_wind.py -v
```

Contributor/developer notes are in `../CONTRIBUTING.md`.
