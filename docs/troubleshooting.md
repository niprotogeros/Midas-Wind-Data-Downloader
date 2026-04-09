# Troubleshooting

## First Launch on Windows Takes Time

- The first shortcut launch can take longer because the batch file creates a
  virtual environment and installs dependencies.
- Extract the repo to a folder where you have write access, not a protected
  location such as `Program Files`.

## Login Fails

- Confirm your CEDA username and password are correct.
- Check that your account has access to MIDAS Open.
- If the token API has a temporary server problem, generate a token manually at
  `https://services.ceda.ac.uk/account/token/` and paste it into the app.

## No Stations Appear

- Reload stations after changing the dataset version or dataset type.
- Make sure the metadata download completed successfully.
- Confirm you are logged in or have pasted a valid token before fetching
  metadata and files.
- Confirm the dataset version is a 6-digit value such as `202507`.

## Map Is Blank or Markers Are Missing

- Reinstall the project dependencies with `pip install -r requirements.txt`.
- Confirm `tkintermapview` and `pyproj` are installed.
- Some metadata rows may not include coordinates. The app can convert eastings
  and northings when that information is available.
- Remember that the map loads with the app, but it shows markers only after
  station metadata is loaded and you click a point to request the nearest
  stations.

## Years Are Not Detected

- The selected station may not have files for the chosen dataset or QC state.
- Try switching between `qc-version-0` and `qc-version-1`.
- The app can fall back to `qc-version-1` if the requested QC directory is not
  present. Check the `Available years` status text to see which QC folder was
  used.
- Check that the station directory naming still matches the expected MIDAS
  patterns for the current dataset version.
