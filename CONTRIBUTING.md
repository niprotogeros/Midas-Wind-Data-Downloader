# Contributing

## Development Setup

1. Create and activate a virtual environment.
2. Install the development dependencies:

```bash
pip install -e ".[dev]"
```

3. Install the runtime requirements if needed:

```bash
pip install -r requirements.txt
```

## Useful Checks

Run the current automated tests:

```bash
python -m pytest test_midas_wind.py -v
```

Run lightweight static checks:

```bash
python -m pyflakes midas_wind_gui.py
python -m mypy midas_wind_gui.py
```

## Documentation

The user-facing documentation lives in `README.md` and `docs/`.

If you change installation, authentication, map behavior, dataset handling, or
download behavior, update the matching Markdown files in the same change.

To build the MkDocs site locally:

```bash
pip install -r requirements-docs.txt
mkdocs build --strict
```

## Windows Launcher

The Windows shortcut/launcher flow depends on these files:

- `windows/Create_MidasWindDownloader_Shortcut.vbs`
- `windows/launch_midas_wind_downloader.bat`

If you change the installation flow, make sure the README and
`docs/getting-started.md` still match the actual launcher behavior.
