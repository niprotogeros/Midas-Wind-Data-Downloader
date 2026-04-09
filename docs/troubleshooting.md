# Troubleshooting

## Login fails

- Confirm your CEDA username and password are correct.
- Check that your account has access to MIDAS Open.
- If the token API has a temporary server problem, generate a token manually at `https://services.ceda.ac.uk/account/token/` and paste it into the app.

## No stations appear

- Reload stations after changing the dataset version or dataset type.
- Make sure the metadata download completed successfully.
- Confirm you are logged in before fetching protected metadata and files.

## Map is blank or markers are missing

- Reinstall the project dependencies with `pip install -r requirements.txt`.
- Confirm `tkintermapview` and `pyproj` are installed.
- Some metadata rows may not include coordinates. The app can convert eastings and northings when that information is available.

## Years are not detected

- The selected station may not have files for the chosen dataset or QC state.
- Try switching between `qc-version-0` and `qc-version-1`.
- Check that the station directory naming still matches the expected MIDAS patterns for the current dataset version.
