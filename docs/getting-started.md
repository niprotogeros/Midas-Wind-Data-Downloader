# Getting Started

## Requirements

- Python 3.10 or later
- A CEDA account with MIDAS Open access
- Internet access to the CEDA services

## Install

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

## Windows launcher

The `windows/` folder includes:

- `launch_midas_wind_downloader.bat` for a one-click start
- `Create_MidasWindDownloader_Shortcut.vbs` for a desktop shortcut

## Quick smoke test

You can verify the app starts cleanly with:

```bash
python midas_wind_gui.py
```

If you are working on the codebase, tests can be run with:

```bash
python -m pytest test_midas_wind.py -v
```
