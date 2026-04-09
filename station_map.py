from __future__ import annotations

import tkinter as tk
from dataclasses import asdict
from typing import Callable, Iterable

from tkinter import ttk

import tkintermapview

from midas_wind_gui import Station


def station_to_dict(station: Station | dict) -> dict:
    if isinstance(station, dict):
        return {
            "src_id": station.get("src_id"),
            "name": station.get("name"),
            "county": station.get("county"),
            "start_year": station.get("start_year"),
            "end_year": station.get("end_year"),
            "latitude": station.get("latitude"),
            "longitude": station.get("longitude"),
        }

    data = asdict(station)
    return {
        "src_id": data.get("src_id"),
        "name": data.get("name"),
        "county": data.get("county"),
        "start_year": data.get("start_year"),
        "end_year": data.get("end_year"),
        "latitude": data.get("latitude"),
        "longitude": data.get("longitude"),
    }


class StationMapWidget(ttk.Frame):
    def __init__(
        self,
        parent,
        on_select: Callable[[int], None] | None = None,
        on_map_click: Callable[[tuple[float, float]], None] | None = None,
    ):
        super().__init__(parent)
        self._on_select = on_select
        self._on_map_click = on_map_click
        self._stations: list[dict] = []
        self._marker_to_station: dict[object, dict] = {}
        self._station_to_marker: dict[int, object] = {}
        self._item_to_station: dict[int, dict] = {}
        self._active_marker: object | None = None
        self._ref_marker: object | None = None
        self._refresh_job: str | None = None

        self.map_view = tkintermapview.TkinterMapView(self, corner_radius=0)
        self.map_view.pack(fill="both", expand=True)
        self.map_view.set_position(54.4, -2.9)
        self.map_view.set_zoom(6)
        self.map_view.add_left_click_map_command(self._handle_map_click)

        self.map_view.canvas.tag_bind("marker", "<Enter>", self._on_marker_enter)
        self.map_view.canvas.tag_bind("marker", "<Leave>", self._on_marker_leave)
        self.map_view.canvas.tag_bind("marker", "<Motion>", self._on_marker_motion)

        self._tooltip = None
        self._tooltip_label = None
        self._tooltip_station = None

        self._schedule_refresh()

    def destroy(self):
        if self._refresh_job:
            self.after_cancel(self._refresh_job)
            self._refresh_job = None
        if self._tooltip and self._tooltip.winfo_exists():
            self._tooltip.destroy()
        super().destroy()

    def set_stations(self, stations: Iterable[Station | dict]):
        self._stations = [station_to_dict(s) for s in stations]
        self.map_view.delete_all_marker()
        self._marker_to_station.clear()
        self._station_to_marker.clear()

        positions = []
        for station in self._stations:
            lat = station.get("latitude")
            lon = station.get("longitude")
            if lat is None or lon is None:
                continue
            marker = self.map_view.set_marker(lat, lon, text="", command=self._marker_clicked)
            self._marker_to_station[marker] = station
            if station.get("src_id") is not None:
                self._station_to_marker[int(station["src_id"])] = marker
            positions.append((lat, lon))

        self._active_marker = None
        self._refresh_marker_lookup()

        if positions:
            min_lat = min(lat for lat, _lon in positions)
            max_lat = max(lat for lat, _lon in positions)
            min_lon = min(lon for _lat, lon in positions)
            max_lon = max(lon for _lat, lon in positions)
            self.map_view.fit_bounding_box((max_lat, min_lon), (min_lat, max_lon))

    def highlight_station(self, station: Station | dict | None):
        if not station:
            return
        src_id = self._station_value(station, "src_id")
        if src_id is None:
            return
        marker = self._station_to_marker.get(int(src_id))
        if not marker:
            return

        if self._active_marker and self._active_marker != marker:
            self._active_marker.set_text(None)
        self._active_marker = marker

        label = self._station_value(station, "name")
        if label:
            marker.set_text(label)

        lat = self._station_value(station, "latitude")
        lon = self._station_value(station, "longitude")
        if lat is not None and lon is not None:
            self.map_view.set_position(lat, lon)
            if self.map_view.zoom < 8:
                self.map_view.set_zoom(8)

    def set_reference_point(self, lat: float, lon: float):
        self.clear_reference_point()
        self._ref_marker = self.map_view.set_marker(lat, lon, text="Selected point")

    def clear_reference_point(self):
        if self._ref_marker is not None:
            try:
                self._ref_marker.delete()
            except Exception:
                pass
            self._ref_marker = None

    def _station_value(self, station: Station | dict, key: str):
        if isinstance(station, dict):
            return station.get(key)
        return getattr(station, key, None)

    def _marker_clicked(self, marker):
        station = self._marker_to_station.get(marker)
        if not station:
            return
        src_id = station.get("src_id")
        if src_id is None:
            return
        if self._on_select:
            self._on_select(int(src_id))

    def _handle_map_click(self, coords):
        if not self._on_map_click:
            return
        try:
            lat, lon = float(coords[0]), float(coords[1])
        except (TypeError, ValueError, IndexError):
            return
        self._on_map_click((lat, lon))

    def _schedule_refresh(self):
        self._refresh_marker_lookup()
        self._refresh_job = self.after(400, self._schedule_refresh)

    def _refresh_marker_lookup(self):
        self._item_to_station = {}
        for marker, station in self._marker_to_station.items():
            for item_id in (marker.polygon, marker.big_circle, marker.canvas_text, marker.canvas_icon):
                if item_id:
                    self._item_to_station[item_id] = station

    def _on_marker_enter(self, event):
        self._update_tooltip(event)

    def _on_marker_motion(self, event):
        self._update_tooltip(event)

    def _on_marker_leave(self, _event):
        self._hide_tooltip()

    def _update_tooltip(self, event):
        station = self._station_from_event(event)
        if not station:
            self._hide_tooltip()
            return

        self._ensure_tooltip()
        if station != self._tooltip_station:
            self._tooltip_label.config(text=self._format_tooltip(station))
            self._tooltip_station = station

        x = event.widget.winfo_rootx() + event.x + 12
        y = event.widget.winfo_rooty() + event.y + 12
        self._tooltip.geometry(f"+{x}+{y}")
        self._tooltip.deiconify()

    def _station_from_event(self, event):
        item = event.widget.find_withtag("current")
        if not item:
            return None
        return self._item_to_station.get(item[0])

    def _format_tooltip(self, station: dict) -> str:
        start = station.get("start_year")
        end = station.get("end_year")
        if start and end:
            years = f"{start}-{end}"
        else:
            years = "Unknown years"
        return (
            f"{station.get('name', 'Unknown')}\n"
            f"ID: {station.get('src_id', 'N/A')}\n"
            f"County: {station.get('county', 'N/A')}\n"
            f"Years: {years}"
        )

    def _ensure_tooltip(self):
        if self._tooltip and self._tooltip.winfo_exists():
            return
        self._tooltip = tk.Toplevel(self)
        self._tooltip.wm_overrideredirect(True)
        self._tooltip.attributes("-topmost", True)
        self._tooltip_label = ttk.Label(
            self._tooltip,
            text="",
            background="#ffffe0",
            relief="solid",
            borderwidth=1,
            padding=(6, 4),
        )
        self._tooltip_label.pack()

    def _hide_tooltip(self):
        if self._tooltip and self._tooltip.winfo_exists():
            self._tooltip.withdraw()
        self._tooltip_station = None
