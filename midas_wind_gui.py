import base64
import csv
import io
import json
import math
import os
import queue
import re
import threading
import time
import importlib
import tkinter as tk
import webbrowser
from datetime import datetime
from dataclasses import dataclass
from tkinter import filedialog, messagebox, ttk

CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".midas_wind_downloader.json")


def _missing_dependency(pkg: str):
    msg = (
        f"Missing dependency: {pkg}. Install with `pip install -r requirements.txt` "
        "or run windows/launch_midas_wind_downloader.bat."
    )
    try:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Missing dependency", msg)
        root.destroy()
    except tk.TclError:
        pass
    raise SystemExit(msg)


def _load_config() -> dict:
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    return data


def _save_config(data: dict) -> None:
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError as e:
        raise RuntimeError(f"Failed to write config: {e}")


def _attach_tooltip(widget: tk.Widget, text: str):
    state: dict[str, tk.Toplevel | None] = {"tip": None}

    def _show(event):
        if state["tip"] and state["tip"].winfo_exists():
            return
        tip = tk.Toplevel(widget)
        tip.wm_overrideredirect(True)
        tip.attributes("-topmost", True)
        label = ttk.Label(
            tip,
            text=text,
            background="#ffffe0",
            relief="solid",
            borderwidth=1,
            padding=(6, 4),
            justify="left",
        )
        label.pack()
        state["tip"] = tip
        _move(event)

    def _move(event):
        tip = state.get("tip")
        if not tip or not tip.winfo_exists():
            return
        x = widget.winfo_rootx() + event.x + 12
        y = widget.winfo_rooty() + event.y + 12
        tip.geometry(f"+{x}+{y}")

    def _hide(_event):
        tip = state.get("tip")
        if tip and tip.winfo_exists():
            tip.destroy()
        state["tip"] = None

    widget.bind("<Enter>", _show)
    widget.bind("<Leave>", _hide)
    widget.bind("<Motion>", _move)


try:
    requests = importlib.import_module("requests")
except ModuleNotFoundError:
    _missing_dependency("requests")

try:
    tkintermapview = importlib.import_module("tkintermapview")
except ModuleNotFoundError:
    _missing_dependency("tkintermapview")

try:
    from pyproj import Transformer

    COORD_TRANSFORMER = Transformer.from_crs("EPSG:27700", "EPSG:4326", always_xy=True)
except Exception:
    COORD_TRANSFORMER = None

# ---------------------------
# CEDA endpoints
# ---------------------------
TOKEN_API = "https://services.ceda.ac.uk/api/token/create/"
TOKEN_PAGE_URL = "https://services.ceda.ac.uk/account/token/"
DATA_CEDA = "https://data.ceda.ac.uk"  # public directory JSON listings via ?json=
DAP_CEDA = "https://dap.ceda.ac.uk"    # authenticated downloads

# ---------------------------
# MIDAS Open dataset profiles
# ---------------------------
PROFILES = {
    # Default (as requested)
    "Hourly weather obs": {
        "dataset_dir": "/badc/ukmo-midas-open/data/uk-hourly-weather-obs",
        "meta_filename": "midas-open_uk-hourly-weather-obs_dv-{dv}_station-metadata.csv",
    },
    "Mean wind obs": {
        "dataset_dir": "/badc/ukmo-midas-open/data/uk-mean-wind-obs",
        "meta_filename": "midas-open_uk-mean-wind-obs_dv-{dv}_station-metadata.csv",
    },
}

# Optional location columns used for map integrations.
LATITUDE_COLS = ("latitude", "lat")
LONGITUDE_COLS = ("longitude", "lon", "long")
EASTING_COLS = ("easting", "eastings", "grid_easting")
NORTHING_COLS = ("northing", "northings", "grid_northing")
MAP_MARKER_LIMIT = 10


@dataclass(frozen=True)
class Station:
    src_id: int
    name: str
    county: str
    start_year: int | None
    end_year: int | None
    latitude: float | None = None
    longitude: float | None = None

    def src_id5(self) -> str:
        return f"{self.src_id:05d}"

    def label(self) -> str:
        yrs = ""
        if self.start_year and self.end_year:
            yrs = f" ({self.start_year}-{self.end_year})"
        return f"{self.src_id5()} | {self.name} | {self.county}{yrs}"


class CedaClient:
    def __init__(self):
        self.token: str | None = None

    def create_token(self, username: str, password: str) -> str:
        """Create a short-lived bearer token using CEDA Token API."""
        from requests.auth import HTTPBasicAuth

        headers = {
            "Accept": "application/json",
            "User-Agent": "midas-wind-downloader/1.0",
        }

        def _short_body(text: str) -> str:
            text = (text or "").strip().replace("\r", " ").replace("\n", " ")
            text = re.sub(r"\s+", " ", text)
            return text[:240]

        last_exc: Exception | None = None
        r = None
        for attempt in range(3):
            try:
                r = requests.post(TOKEN_API, headers=headers, auth=HTTPBasicAuth(username, password), timeout=30)
            except Exception as e:
                last_exc = e
                time.sleep(0.6 * (attempt + 1))
                continue

            if r.status_code in (500, 502, 503, 504):
                # Transient server-side error; retry with backoff.
                time.sleep(0.6 * (attempt + 1))
                continue
            break

        if r is None:
            raise RuntimeError(f"Token request failed (network error): {last_exc}")

        if r.status_code != 200:
            details = ""
            try:
                details = str(r.json())
            except Exception:
                details = _short_body(r.text)

            if r.status_code >= 500:
                raise RuntimeError(
                    "Token request failed: server error from CEDA (HTTP "
                    f"{r.status_code}). Try again later. If this keeps failing, "
                    "generate a token at https://services.ceda.ac.uk/account/token/ "
                    "and use the 'Use token' option in the app. "
                    f"Details: {details}"
                )

            raise RuntimeError(f"Token request failed: HTTP {r.status_code}. Details: {details}")

        try:
            data = r.json()
        except Exception:
            raise RuntimeError(f"Token request returned non-JSON response. Details: {_short_body(r.text)}")

        tok = data.get("access_token")
        if not tok:
            raise RuntimeError(f"Unexpected token response: {data}")
        self.token = tok
        return tok

    def set_token(self, token: str):
        token = (token or "").strip()
        if not token:
            raise RuntimeError("Token is empty.")
        self.token = token

    def _auth_headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def list_dir_json(self, archive_dir_path: str) -> dict:
        """List a CEDA archive directory using the built-in JSON listing (no auth)."""
        url = f"{DATA_CEDA}{archive_dir_path}/?json="
        r = requests.get(url, timeout=60)
        if r.status_code != 200:
            raise RuntimeError(f"JSON listing failed: {r.status_code} {url}")
        return r.json()

    def download_text(self, archive_file_path: str) -> str:
        """Download a text file via dap.ceda.ac.uk (auth required)."""
        url = f"{DAP_CEDA}{archive_file_path}?download=1"
        r = requests.get(url, headers=self._auth_headers(), timeout=120)
        if r.status_code == 401:
            raise RuntimeError("Unauthorized (401). Token missing/expired or no dataset access.")
        if r.status_code != 200:
            raise RuntimeError(f"Download failed: {r.status_code} {url}")
        text = r.text
        if not text.strip():
            raise RuntimeError("Downloaded empty response for metadata. Check token and dataset access.")
        head = text.lstrip()[:200].lower()
        if head.startswith("<!doctype") or head.startswith("<html"):
            raise RuntimeError(
                "Downloaded HTML instead of CSV metadata. Token may be invalid or access is missing. "
                "Try re-login or paste a fresh token from https://services.ceda.ac.uk/account/token/."
            )
        return text

    def download_file(self, archive_file_path: str, out_path: str, progress_cb=None):
        """Stream download a file via dap.ceda.ac.uk (auth required)."""
        url = f"{DAP_CEDA}{archive_file_path}?download=1"
        with requests.get(url, headers=self._auth_headers(), stream=True, timeout=240) as r:
            if r.status_code == 401:
                raise RuntimeError("Unauthorized (401). Token missing/expired or no dataset access.")
            if r.status_code != 200:
                raise RuntimeError(f"Download failed: {r.status_code} {url}")

            total = int(r.headers.get("Content-Length", "0") or 0)
            os.makedirs(os.path.dirname(out_path), exist_ok=True)

            done = 0
            with open(out_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=1024 * 256):
                    if not chunk:
                        continue
                    f.write(chunk)
                    done += len(chunk)
                    if progress_cb:
                        progress_cb(done, total)


def _pick_col(fieldnames, candidates):
    f = {name.lower(): name for name in fieldnames}
    for c in candidates:
        if c.lower() in f:
            return f[c.lower()]
    for lc, orig in f.items():
        for c in candidates:
            if c.lower() in lc:
                return orig
    return None


def _pick_col_exact(fieldnames, candidates):
    f = {name.lower(): name for name in fieldnames}
    for c in candidates:
        key = c.lower()
        if key in f:
            return f[key]
    return None


def _find_header_row(lines: list[str]) -> int | None:
    def _has_any(row_vals, candidates) -> bool:
        return any(c in row_vals for c in candidates)

    for idx, row in enumerate(csv.reader(lines)):
        if not row:
            continue
        vals = [c.strip().lower() for c in row]
        if (
            _has_any(vals, ["src_id", "source_id"])
            and _has_any(vals, ["station_name", "name", "site_name"])
            and _has_any(vals, ["county", "historic_county"])
        ):
            return idx
    return None


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return r * c


def parse_station_metadata(csv_text: str) -> list[Station]:
    lines = csv_text.splitlines()
    if not lines:
        raise RuntimeError("Station metadata CSV has no header row.")

    def _build_reader(start_idx: int = 0):
        return csv.DictReader(io.StringIO("\n".join(lines[start_idx:])))

    reader = _build_reader()
    if not reader.fieldnames:
        raise RuntimeError("Station metadata CSV has no header row.")

    fn = reader.fieldnames
    col_src = _pick_col(fn, ["src_id", "source_id"])
    col_name = _pick_col(fn, ["station_name", "name", "site_name"])
    col_county = _pick_col(fn, ["county", "historic_county"])
    col_start = _pick_col(fn, ["start_year", "year_start", "start"])
    col_end = _pick_col(fn, ["end_year", "year_end", "end"])
    col_lat = _pick_col(fn, list(LATITUDE_COLS))
    col_lon = _pick_col(fn, list(LONGITUDE_COLS))
    col_easting = _pick_col(fn, list(EASTING_COLS))
    col_northing = _pick_col(fn, list(NORTHING_COLS))

    if not (col_src and col_name and col_county):
        header_idx = _find_header_row(lines)
        if header_idx is not None:
            reader = _build_reader(header_idx)
            fn = reader.fieldnames or []
            col_src = _pick_col(fn, ["src_id", "source_id"])
            col_name = _pick_col(fn, ["station_name", "name", "site_name"])
            col_county = _pick_col(fn, ["county", "historic_county"])
            col_start = _pick_col(fn, ["start_year", "year_start", "start"])
            col_end = _pick_col(fn, ["end_year", "year_end", "end"])
            col_lat = _pick_col(fn, list(LATITUDE_COLS))
            col_lon = _pick_col(fn, list(LONGITUDE_COLS))
            col_easting = _pick_col(fn, list(EASTING_COLS))
            col_northing = _pick_col(fn, list(NORTHING_COLS))

    if not (col_src and col_name and col_county):
        raise RuntimeError(f"Could not detect required columns. Found: {fn}")

    def _to_int(x):
        x = (x or "").strip()
        if not x:
            return None
        try:
            return int(float(x))
        except ValueError:
            return None

    def _to_float(x):
        x = (x or "").strip()
        if not x:
            return None
        x = x.replace(",", "")
        m = re.match(r"^([+-]?[0-9]+(?:\.[0-9]+)?)([NSEW])?$", x, re.IGNORECASE)
        if m:
            val = float(m.group(1))
            suf = (m.group(2) or "").upper()
            if suf in ("S", "W"):
                val = -abs(val)
            return val
        try:
            return float(x)
        except ValueError:
            return None

    out: list[Station] = []
    for row in reader:
        src_raw = (row.get(col_src) or "").strip()
        try:
            src_id = int(float(src_raw))
        except ValueError:
            continue

        name = (row.get(col_name) or "").strip()
        county = (row.get(col_county) or "").strip()
        if not name or not county:
            continue

        syear = _to_int(row.get(col_start)) if col_start else None
        eyear = _to_int(row.get(col_end)) if col_end else None
        lat = _to_float(row.get(col_lat)) if col_lat else None
        lon = _to_float(row.get(col_lon)) if col_lon else None
        east = _to_float(row.get(col_easting)) if col_easting else None
        north = _to_float(row.get(col_northing)) if col_northing else None
        if (lat is None or lon is None) and east is not None and north is not None and COORD_TRANSFORMER:
            conv_lon, conv_lat = COORD_TRANSFORMER.transform(east, north)
            if lat is None:
                lat = conv_lat
            if lon is None:
                lon = conv_lon
        out.append(
            Station(
                src_id=src_id,
                name=name,
                county=county,
                start_year=syear,
                end_year=eyear,
                latitude=lat,
                longitude=lon,
            )
        )

    # De-dup by (src_id, county)
    seen: dict[tuple[int, str], Station] = {}
    for s in out:
        key = (s.src_id, s.county)
        if key not in seen or len(s.name) > len(seen[key].name):
            seen[key] = s

    stations = list(seen.values())
    stations.sort(key=lambda x: (x.county.lower(), x.src_id))
    return stations


def extract_dir_src_id(dir_name: str) -> int | None:
    # common pattern: 00708_heathrow
    m = re.match(r"^(\d{1,6})[_-].*$", dir_name)
    if not m:
        return None
    try:
        return int(m.group(1))
    except ValueError:
        return None


def json_item_type(it) -> str:
    # CEDA JSON listing can use different keys across services; normalize.
    t = (it.get("type") or "").lower()
    if t in ("dir", "directory", "folder"):
        return "dir"
    if t in ("file",):
        return "file"
    return t


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("MIDAS Wind Downloader (CEDA) — Hourly RAW default, Mean optional")
        self.geometry("1600x860")

        _icon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "windows", "MidasWindDownloader.ico")
        if os.path.exists(_icon):
            self.iconbitmap(_icon)

        self.client = CedaClient()
        self.stations: list[Station] = []
        self.label_to_station: dict[str, Station] = {}

        self.selected_station: Station | None = None
        self.available_year_files: dict[int, str] = {}  # year -> archive file path

        self.ui_q: queue.Queue = queue.Queue()
        self.worker: threading.Thread | None = None
        self.map_widget = None
        self.map_status_var = tk.StringVar(
            value="Map ready. Login and reload stations, then click a point."
        )
        self.map_placeholder = None
        self.map_point: tuple[float, float] | None = None

        self._build_ui()
        self.after_idle(self.open_map)
        self._load_saved_credentials()

    # ---------------- UI ----------------
    def _build_ui(self):
        pad = {"padx": 8, "pady": 6}

        main = ttk.PanedWindow(self, orient="horizontal")
        main.pack(fill="both", expand=True)

        left = ttk.Frame(main)
        right = ttk.Frame(main)

        main.add(left, weight=3)
        main.add(right, weight=4)

        auth = ttk.LabelFrame(left, text="1) Authenticate (CEDA Token API)")
        auth.pack(fill="x", **pad)

        ttk.Label(auth, text="Username:").grid(row=0, column=0, sticky="w", padx=6, pady=6)
        self.user_var = tk.StringVar()
        ttk.Entry(auth, textvariable=self.user_var, width=28).grid(row=0, column=1, sticky="w", padx=6, pady=6)

        ttk.Label(auth, text="Password:").grid(row=0, column=2, sticky="w", padx=6, pady=6)
        self.pass_var = tk.StringVar()
        ttk.Entry(auth, textvariable=self.pass_var, width=28, show="*").grid(row=0, column=3, sticky="w", padx=6, pady=6)

        self.login_btn = ttk.Button(auth, text="Login", command=self.on_login)
        self.login_btn.grid(row=0, column=4, sticky="w", padx=6, pady=6)

        ttk.Label(auth, text="Or paste token:").grid(row=1, column=0, sticky="w", padx=6, pady=6)
        self.token_var = tk.StringVar(value="")
        ttk.Entry(auth, textvariable=self.token_var, width=62).grid(row=1, column=1, columnspan=3, sticky="we", padx=6, pady=6)
        ttk.Button(auth, text="Use token", command=self.on_use_token).grid(row=1, column=4, sticky="w", padx=6, pady=6)

        ttk.Label(auth, text="Saved details:").grid(row=2, column=0, sticky="w", padx=6, pady=4)
        ttk.Button(auth, text="Load saved", command=self.on_load_saved).grid(row=2, column=1, sticky="w", padx=6, pady=4)
        ttk.Button(auth, text="Save token", command=self.on_save_token).grid(row=2, column=2, sticky="w", padx=6, pady=4)
        ttk.Button(auth, text="Open token page", command=self.open_token_page).grid(row=2, column=3, sticky="w", padx=6, pady=4)

        self.status_var = tk.StringVar(value="Not logged in.")
        ttk.Label(auth, textvariable=self.status_var).grid(row=3, column=0, columnspan=5, sticky="w", padx=6, pady=4)

        auth.grid_columnconfigure(3, weight=1)

        ds = ttk.LabelFrame(left, text="2) Dataset + data state")
        ds.pack(fill="x", **pad)

        ttk.Label(ds, text="Dataset version (YYYYMM):").grid(row=0, column=0, sticky="w", padx=6, pady=6)
        self.dv_var = tk.StringVar(value="202507")
        ttk.Entry(ds, textvariable=self.dv_var, width=10).grid(row=0, column=1, sticky="w", padx=6, pady=6)

        ttk.Label(ds, text="Dataset:").grid(row=0, column=2, sticky="w", padx=6, pady=6)
        self.dataset_var = tk.StringVar(value="Hourly weather obs")
        self.dataset_combo = ttk.Combobox(
            ds,
            textvariable=self.dataset_var,
            state="readonly",
            width=24,
            values=list(PROFILES.keys()),
        )
        self.dataset_combo.grid(row=0, column=3, sticky="w", padx=6, pady=6)
        self.dataset_combo.bind("<<ComboboxSelected>>", lambda _ev: self.reload_stations())

        ttk.Label(ds, text="Data state:").grid(row=1, column=0, sticky="w", padx=6, pady=6)
        self.qc_var = tk.StringVar(value="0")  # RAW default
        ttk.Radiobutton(ds, text="RAW (qc-version-0)", value="0", variable=self.qc_var, command=self.rescan_years_if_ready).grid(
            row=1, column=1, columnspan=2, sticky="w", padx=4, pady=6
        )
        ttk.Radiobutton(ds, text="Latest/QC (qc-version-1)", value="1", variable=self.qc_var, command=self.rescan_years_if_ready).grid(
            row=1, column=3, columnspan=2, sticky="w", padx=4, pady=6
        )

        info = ttk.Label(ds, text="i", relief="solid", borderwidth=1, padding=(4, 1))
        info.grid(row=1, column=5, sticky="w", padx=6, pady=6)
        _attach_tooltip(
            info,
            "qc-version-0: raw observations.\n"
            "qc-version-1: quality-controlled data (latest).",
        )

        ttk.Button(ds, text="Reload stations", command=self.reload_stations).grid(row=1, column=6, sticky="w", padx=6, pady=6)

        st = ttk.LabelFrame(left, text="3) Station selection")
        st.pack(fill="x", **pad)

        ttk.Label(st, text="Search:").grid(row=0, column=0, sticky="w", padx=6, pady=6)
        self.search_var = tk.StringVar()
        e = ttk.Entry(st, textvariable=self.search_var, width=60)
        e.grid(row=0, column=1, sticky="we", padx=6, pady=6)
        e.bind("<KeyRelease>", lambda _ev: self.apply_filter())

        self.map_btn = ttk.Button(st, text="Map opens on launch", state="disabled")
        self.map_btn.grid(row=0, column=2, sticky="w", padx=6, pady=6)
        map_info = ttk.Label(st, text="i", relief="solid", borderwidth=1, padding=(4, 1))
        map_info.grid(row=0, column=3, sticky="w", padx=4, pady=6)
        _attach_tooltip(
            map_info,
            "The map opens automatically. Click a\n"
            "point to show the 10 nearest stations.\n"
            "Use Clear map\n"
            "selection to reset.",
        )

        ttk.Label(st, text="Station:").grid(row=1, column=0, sticky="w", padx=6, pady=6)
        self.station_var = tk.StringVar(value="")
        self.station_combo = ttk.Combobox(st, textvariable=self.station_var, state="readonly", width=95, values=[])
        self.station_combo.grid(row=1, column=1, sticky="we", padx=6, pady=6)
        self.station_combo.bind("<<ComboboxSelected>>", lambda _ev: self.on_station_selected())

        st.grid_columnconfigure(1, weight=1)

        self.station_info_var = tk.StringVar(value="No station selected.")
        ttk.Label(st, textvariable=self.station_info_var).grid(row=2, column=0, columnspan=2, sticky="w", padx=6, pady=4)

        yrs = ttk.LabelFrame(left, text="4) Years")
        yrs.pack(fill="x", **pad)

        self.avail_var = tk.StringVar(value="Available years: (select station to scan)")
        ttk.Label(yrs, textvariable=self.avail_var).grid(row=0, column=0, columnspan=10, sticky="w", padx=6, pady=6)

        ttk.Label(yrs, text="Start year:").grid(row=1, column=0, sticky="w", padx=6, pady=6)
        self.y1_var = tk.StringVar(value="")
        ttk.Entry(yrs, textvariable=self.y1_var, width=8).grid(row=1, column=1, sticky="w", padx=6, pady=6)

        ttk.Label(yrs, text="End year:").grid(row=1, column=2, sticky="w", padx=6, pady=6)
        self.y2_var = tk.StringVar(value="")
        ttk.Entry(yrs, textvariable=self.y2_var, width=8).grid(row=1, column=3, sticky="w", padx=6, pady=6)

        ttk.Label(yrs, text="Quick:").grid(row=1, column=4, sticky="w", padx=6, pady=6)
        self.quick_var = tk.StringVar(value="custom")
        for i, n in enumerate([10, 15, 30]):
            ttk.Radiobutton(yrs, text=f"Last {n}", value=str(n), variable=self.quick_var, command=self.apply_quick).grid(
                row=1, column=5 + i, sticky="w", padx=4, pady=6
            )
        ttk.Radiobutton(yrs, text="Custom", value="custom", variable=self.quick_var).grid(row=1, column=8, sticky="w", padx=4, pady=6)

        dl = ttk.LabelFrame(left, text="5) Download")
        dl.pack(fill="both", expand=True, **pad)

        self.progress = ttk.Progressbar(dl, orient="horizontal", mode="determinate")
        self.progress.pack(fill="x", padx=8, pady=6)

        self.log = tk.Text(dl, height=12)
        self.log.pack(fill="both", expand=True, padx=8, pady=6)

        self.download_btn = ttk.Button(dl, text="Download selected years…", command=self.download)
        self.download_btn.pack(anchor="w", padx=8, pady=6)
        self.download_btn["state"] = "disabled"

        map_frame = ttk.LabelFrame(right, text="Station map")
        map_frame.pack(fill="both", expand=True, padx=8, pady=6)
        self.map_container = ttk.Frame(map_frame)
        self.map_container.pack(fill="both", expand=True, padx=6, pady=6)
        self.map_placeholder = ttk.Label(
            self.map_container,
            textvariable=self.map_status_var,
            anchor="center",
            justify="center",
        )
        self.map_placeholder.pack(fill="both", expand=True)

        map_controls = ttk.Frame(map_frame)
        map_controls.pack(fill="x", padx=6, pady=(0, 6))
        ttk.Label(map_controls, textvariable=self.map_status_var).pack(side="left", fill="x", expand=True)
        self.clear_map_btn = ttk.Button(map_controls, text="Clear map selection", command=self.clear_map_selection)
        self.clear_map_btn.pack(side="right")
        self.clear_map_btn["state"] = "disabled"

    def _load_saved_credentials(self):
        data = _load_config()
        if not data:
            return
        username = data.get("username")
        token = data.get("token")
        if username:
            self.user_var.set(username)
        if token:
            self.token_var.set(token)
            self.status_var.set("Saved token loaded. Click Use token to authenticate.")

    # ---------------- Helpers ----------------
    def log_line(self, msg: str):
        self.log.insert("end", msg + "\n")
        self.log.see("end")

    def profile(self) -> dict:
        return PROFILES[self.dataset_var.get()]

    def dataset_dir(self) -> str:
        return self.profile()["dataset_dir"]

    def meta_path(self, dv: str) -> str:
        fn = self.profile()["meta_filename"].format(dv=dv)
        return f"{self.dataset_dir()}/dataset-version-{dv}/{fn}"

    def qc_dir_name(self) -> str:
        return f"qc-version-{self.qc_var.get().strip() or '0'}"

    # ---------------- Actions ----------------
    def on_login(self):
        u = self.user_var.get().strip()
        p = self.pass_var.get()
        if not u or not p:
            messagebox.showerror("Login", "Please enter username and password.")
            return
        self.login_btn["state"] = "disabled"
        self.status_var.set("Logging in…")
        self.update_idletasks()
        try:
            self.client.create_token(u, p)
            self.status_var.set("Logged in. Loading stations…")
            self.reload_stations()
        except Exception as e:
            self.status_var.set("Login failed.")
            messagebox.showerror("Login failed", str(e))
        finally:
            self.login_btn["state"] = "normal"

    def on_use_token(self):
        tok = self.token_var.get().strip()
        if not tok:
            messagebox.showerror("Token", "Please paste an access token.")
            return

        try:
            self.client.set_token(tok)
            self.status_var.set("Token set. Loading stations…")
            self.reload_stations()
        except Exception as e:
            self.status_var.set("Token rejected.")
            messagebox.showerror("Token", str(e))

    def on_load_saved(self):
        data = _load_config()
        if not data:
            messagebox.showerror("Load saved", "No saved login details found.")
            return
        username = data.get("username")
        token = data.get("token")
        if username:
            self.user_var.set(username)
        if token:
            self.token_var.set(token)
            self.status_var.set("Loaded saved details. Click Use token to authenticate.")
        else:
            self.status_var.set("Loaded saved username. Enter password or paste token.")

    def on_save_token(self):
        username = self.user_var.get().strip()
        token = self.token_var.get().strip()
        if not username and not token:
            messagebox.showerror("Save token", "Enter a username and/or token to save.")
            return

        data = {}
        if username:
            data["username"] = username
        if token:
            data["token"] = token
        data["saved_at"] = datetime.utcnow().replace(microsecond=0).isoformat() + "Z"

        try:
            _save_config(data)
        except Exception as e:
            messagebox.showerror("Save token", str(e))
            return

        self.status_var.set("Saved login details.")

    def open_token_page(self):
        try:
            webbrowser.open(TOKEN_PAGE_URL)
        except Exception as e:
            messagebox.showerror("Token page", f"Failed to open browser: {e}")

    def reload_stations(self):
        if not self.client.token:
            messagebox.showerror("Stations", "Please login first.")
            return
        dv = self.dv_var.get().strip()
        if not re.fullmatch(r"\d{6}", dv):
            messagebox.showerror("Dataset version", "Dataset version must be 6 digits like 202507.")
            return

        # reset UI
        self.selected_station = None
        self.available_year_files = {}
        self.station_var.set("")
        self.station_combo["values"] = []
        self.avail_var.set("Available years: (select station to scan)")
        self.download_btn["state"] = "disabled"

        try:
            meta = self.meta_path(dv)
            self.log_line(f"Loading station metadata: {meta}")
            text = self.client.download_text(meta)
            self.stations = parse_station_metadata(text)
            self.label_to_station = {s.label(): s for s in self.stations}
            self.apply_filter()
            self.status_var.set(f"Ready. {self.dataset_var.get()} dv={dv}.")
            self.log_line(f"Loaded {len(self.stations)} stations.")
            self._refresh_map_markers()
        except Exception as e:
            self.status_var.set("Error loading stations.")
            messagebox.showerror("Stations", str(e))

    def apply_filter(self):
        q = self.search_var.get().strip().lower()
        if not self.stations:
            self.station_combo["values"] = []
            return

        out = []
        for s in self.stations:
            hay = f"{s.src_id5()} {s.name} {s.county}".lower()
            if (not q) or (q in hay):
                out.append(s.label())
            if len(out) >= 900:
                break

        self.station_combo["values"] = out

    def open_map(self):
        if self.map_widget:
            return

        try:
            from station_map import StationMapWidget
        except ImportError:
            messagebox.showerror(
                "Map",
                "Map view requires tkintermapview. Reinstall requirements to include it.",
            )
            return

        self.map_widget = StationMapWidget(
            self.map_container,
            on_select=self._select_station_from_map,
            on_map_click=self._on_map_click,
        )
        self.map_widget.pack(fill="both", expand=True)
        if self.map_placeholder and self.map_placeholder.winfo_exists():
            self.map_placeholder.destroy()
        self.map_placeholder = None
        self.map_widget.set_stations([])
        if self.stations:
            self.map_status_var.set("Map ready. Click a point to show nearest stations.")
        else:
            self.map_status_var.set("Map ready. Login and reload stations, then click a point.")

    def _select_station_from_map(self, src_id: int):
        def _apply():
            station = next((s for s in self.stations if s.src_id == src_id), None)
            if not station:
                return
            self.search_var.set("")
            self.apply_filter()
            self.station_var.set(station.label())
            self.on_station_selected()

        self.after(0, _apply)

    def _on_map_click(self, coords: tuple[float, float]):
        try:
            lat, lon = float(coords[0]), float(coords[1])
        except (TypeError, ValueError, IndexError):
            return
        self.map_point = (lat, lon)
        if self.clear_map_btn:
            self.clear_map_btn["state"] = "normal"
        if self.map_widget:
            self.map_widget.set_reference_point(lat, lon)
        self._refresh_map_markers()

    def clear_map_selection(self):
        self.map_point = None
        if self.clear_map_btn:
            self.clear_map_btn["state"] = "disabled"
        if self.map_widget:
            self.map_widget.clear_reference_point()
        if self.stations:
            self.map_status_var.set("Map ready. Click a point to show nearest stations.")
        else:
            self.map_status_var.set("Map ready. Login and reload stations, then click a point.")
        if self.map_widget:
            self.map_widget.set_stations([])

    def _refresh_map_markers(self):
        if not self.map_widget:
            return
        stations_with_coords = [s for s in self.stations if s.latitude is not None and s.longitude is not None]
        if not stations_with_coords:
            if not self.stations:
                self.map_status_var.set("No stations loaded yet. Login and reload stations.")
            else:
                self.map_status_var.set("Stations loaded but no latitude/longitude found.")
            self.map_widget.set_stations([])
            return

        if not self.map_point:
            self.map_status_var.set("Map ready. Click a point to show nearest stations.")
            self.map_widget.set_stations([])
            return

        lat0, lon0 = self.map_point

        def _dist(s: Station) -> float:
            return _haversine_km(lat0, lon0, float(s.latitude), float(s.longitude))

        ranked = sorted(stations_with_coords, key=_dist)
        filtered = ranked[:MAP_MARKER_LIMIT]
        self.map_status_var.set(
            f"Showing {len(filtered)} nearest stations to {lat0:.3f}, {lon0:.3f}."
        )
        self.map_widget.set_reference_point(lat0, lon0)
        self.map_widget.set_stations(filtered)

    def on_station_selected(self):
        label = self.station_var.get()
        s = self.label_to_station.get(label)
        if not s:
            return
        self.selected_station = s
        self.station_info_var.set(f"Selected: {s.label()}")
        self.available_year_files = {}
        self.avail_var.set("Available years: scanning…")
        self.download_btn["state"] = "disabled"
        if self.map_widget:
            self.map_widget.highlight_station(s)

        threading.Thread(target=self._scan_years_worker, daemon=True).start()

    def rescan_years_if_ready(self):
        if self.selected_station:
            self.on_station_selected()

    def _scan_years_worker(self):
        try:
            dv = self.dv_var.get().strip()
            s = self.selected_station
            if not s:
                return

            # county directory
            county_dir = f"{self.dataset_dir()}/dataset-version-{dv}/{s.county}"
            listing = self.client.list_dir_json(county_dir)
            items = listing.get("items", [])

            # find station directory
            station_dirs = [it for it in items if json_item_type(it) == "dir"]
            matches = []
            for it in station_dirs:
                name = it.get("name", "")
                sid = extract_dir_src_id(name)
                if sid is not None and sid == s.src_id:
                    matches.append(it)
            if not matches:
                pref = s.src_id5()
                for it in station_dirs:
                    if str(it.get("name", "")).startswith(pref):
                        matches.append(it)
            if not matches:
                raise RuntimeError(f"Could not locate station directory for src_id={s.src_id5()} in county={s.county}")

            station_path = matches[0].get("path")
            if not station_path:
                raise RuntimeError("Station directory path missing from JSON listing.")

            st_listing = self.client.list_dir_json(station_path)
            qc_dirs = [it for it in st_listing.get("items", []) if json_item_type(it) == "dir" and str(it.get("name", "")).startswith("qc-version-")]

            wanted = self.qc_dir_name()
            qc = next((it for it in qc_dirs if it.get("name") == wanted), None)
            if not qc:
                # fallback to qc-version-1 if requested not present
                qc = next((it for it in qc_dirs if it.get("name") == "qc-version-1"), None)
            if not qc:
                raise RuntimeError("No qc-version directory found for this station.")

            qc_path = qc.get("path")
            if not qc_path:
                raise RuntimeError("QC directory path missing from JSON listing.")

            qc_listing = self.client.list_dir_json(qc_path)
            files = [it for it in qc_listing.get("items", []) if json_item_type(it) == "file" and str(it.get("name", "")).lower().endswith(".csv")]

            year_map: dict[int, str] = {}
            for it in files:
                name = str(it.get("name", ""))
                m = re.search(r"(\d{4})\.csv$", name)
                if not m:
                    continue
                y = int(m.group(1))
                path = it.get("path")
                if path:
                    year_map[y] = path

            if not year_map:
                raise RuntimeError("No yearly CSV files detected for this station/QC version.")

            year_map = dict(sorted(year_map.items()))
            years = list(year_map.keys())

            self.ui_q.put(("scan_done", years, year_map, qc.get("name", "")))
        except Exception as e:
            self.ui_q.put(("scan_err", str(e)))
        finally:
            self.after(100, self._poll_ui_q)

    def _poll_ui_q(self):
        try:
            while True:
                msg = self.ui_q.get_nowait()
                kind = msg[0]
                if kind == "scan_done":
                    years, year_map, qc_name = msg[1], msg[2], msg[3]
                    self.available_year_files = year_map
                    self.avail_var.set(f"Available years: {years[0]} … {years[-1]} (count={len(years)}) | using {qc_name}")
                    self.y1_var.set(str(years[0]))
                    self.y2_var.set(str(years[-1]))
                    if self.quick_var.get() != "custom":
                        self.apply_quick()
                    self.download_btn["state"] = "normal"
                elif kind == "scan_err":
                    self.available_year_files = {}
                    self.avail_var.set("Available years: scan failed.")
                    self.download_btn["state"] = "disabled"
                    messagebox.showerror("Year scan", msg[1])
        except queue.Empty:
            return

    def apply_quick(self):
        if not self.available_year_files:
            return
        val = self.quick_var.get()
        if val == "custom":
            return
        try:
            n = int(val)
        except ValueError:
            return
        years = list(self.available_year_files.keys())
        y2 = years[-1]
        y1 = max(years[0], y2 - n + 1)
        self.y1_var.set(str(y1))
        self.y2_var.set(str(y2))

    def download(self):
        if not self.selected_station:
            messagebox.showerror("Download", "Select a station first.")
            return
        if not self.available_year_files:
            messagebox.showerror("Download", "No years available (scan not complete or failed).")
            return

        try:
            y1 = int(self.y1_var.get().strip())
            y2 = int(self.y2_var.get().strip())
            if y2 < y1:
                y1, y2 = y2, y1
        except ValueError:
            messagebox.showerror("Download", "Enter valid start/end years.")
            return

        years = [y for y in self.available_year_files.keys() if y1 <= y <= y2]
        if not years:
            messagebox.showerror("Download", "No years in the selected range.")
            return

        outdir = filedialog.askdirectory(title="Choose download folder")
        if not outdir:
            return

        s = self.selected_station
        dv = self.dv_var.get().strip()

        safe_station = re.sub(r"[^A-Za-z0-9_-]+", "_", s.name.strip())
        dataset_tag = re.sub(r"[^A-Za-z0-9_-]+", "_", self.dataset_var.get())
        subdir = os.path.join(outdir, f"{dv}_{dataset_tag}_{s.src_id5()}_{safe_station}")

        plan = []
        for y in years:
            archive_path = self.available_year_files[y]
            fname = os.path.basename(archive_path)
            plan.append((y, archive_path, os.path.join(subdir, fname)))

        if self.worker and self.worker.is_alive():
            messagebox.showwarning("Download", "A download is already running.")
            return

        self.progress["value"] = 0
        self.progress["maximum"] = len(plan)
        self.download_btn["state"] = "disabled"
        self.status_var.set("Downloading…")
        self.log_line(f"Downloading {len(plan)} files to: {subdir}")

        self.worker = threading.Thread(target=self._download_worker, args=(plan,), daemon=True)
        self.worker.start()
        self.after(200, self._poll_download_q)

    def _download_worker(self, plan):
        try:
            for i, (year, archive_path, out_path) in enumerate(plan, start=1):
                self.ui_q.put(("dlog", f"[{i}/{len(plan)}] {year} -> {os.path.basename(out_path)}"))
                last_emit = time.time()

                def cb(done, total):
                    nonlocal last_emit
                    if time.time() - last_emit > 0.2:
                        self.ui_q.put(("dbytes", done, total))
                        last_emit = time.time()

                self.client.download_file(archive_path, out_path, progress_cb=cb)
                self.ui_q.put(("dstep", 1))

            self.ui_q.put(("ddone",))
        except Exception as e:
            self.ui_q.put(("derror", str(e)))

    def _poll_download_q(self):
        try:
            while True:
                msg = self.ui_q.get_nowait()
                kind = msg[0]

                if kind == "dlog":
                    self.log_line(msg[1])

                elif kind == "dbytes":
                    done, total = msg[1], msg[2]
                    if total > 0:
                        self.status_var.set(f"Downloading… {done/1024/1024:.1f} / {total/1024/1024:.1f} MB")
                    else:
                        self.status_var.set(f"Downloading… {done/1024/1024:.1f} MB")

                elif kind == "dstep":
                    self.progress["value"] = self.progress["value"] + 1

                elif kind == "ddone":
                    self.status_var.set("Download complete.")
                    self.download_btn["state"] = "normal"
                    messagebox.showinfo("Download", "All downloads completed.")

                elif kind == "derror":
                    self.status_var.set("Download failed.")
                    self.download_btn["state"] = "normal"
                    messagebox.showerror("Download failed", msg[1])

        except queue.Empty:
            pass

        if self.worker and self.worker.is_alive():
            self.after(250, self._poll_download_q)
        else:
            if self.available_year_files:
                self.download_btn["state"] = "normal"


if __name__ == "__main__":
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MidasWindDownloader.1.0")
    except Exception:
        pass
    app = App()
    app.mainloop()
