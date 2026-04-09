import unittest

from midas_wind_gui import (
    Station,
    CedaClient,
    parse_station_metadata,
    extract_dir_src_id,
    json_item_type,
    PROFILES,
    COORD_TRANSFORMER,
)


class TestStation(unittest.TestCase):
    def test_station_creation(self):
        s = Station(src_id=708, name="Heathrow", county="Middlesex", start_year=2000, end_year=2020)
        self.assertEqual(s.src_id, 708)
        self.assertEqual(s.name, "Heathrow")
        self.assertEqual(s.county, "Middlesex")

    def test_src_id5(self):
        s = Station(src_id=708, name="Heathrow", county="Middlesex", start_year=2000, end_year=2020)
        self.assertEqual(s.src_id5(), "00708")

    def test_label(self):
        s = Station(src_id=708, name="Heathrow", county="Middlesex", start_year=2000, end_year=2020)
        self.assertEqual(s.label(), "00708 | Heathrow | Middlesex (2000-2020)")

        s2 = Station(src_id=123, name="Test", county="Test", start_year=None, end_year=None)
        self.assertEqual(s2.label(), "00123 | Test | Test")


class TestExtractDirSrcId(unittest.TestCase):
    def test_extract_with_underscore(self):
        self.assertEqual(extract_dir_src_id("00708_heathrow"), 708)

    def test_extract_with_dash(self):
        self.assertEqual(extract_dir_src_id("123-xyz"), 123)

    def test_extract_single_digit(self):
        self.assertEqual(extract_dir_src_id("0_xyz"), 0)

    def test_extract_max_digits(self):
        self.assertEqual(extract_dir_src_id("999999_xyz"), 999999)

    def test_extract_invalid(self):
        self.assertIsNone(extract_dir_src_id("invalid"))
        self.assertIsNone(extract_dir_src_id(""))
        self.assertIsNone(extract_dir_src_id("9999999_xyz"))


class TestJsonItemType(unittest.TestCase):
    def test_dir_variants(self):
        self.assertEqual(json_item_type({"type": "dir"}), "dir")
        self.assertEqual(json_item_type({"type": "directory"}), "dir")
        self.assertEqual(json_item_type({"type": "folder"}), "dir")

    def test_file(self):
        self.assertEqual(json_item_type({"type": "file"}), "file")

    def test_unknown(self):
        self.assertEqual(json_item_type({"type": "unknown"}), "unknown")
        self.assertEqual(json_item_type({}), "")
        self.assertEqual(json_item_type({"type": None}), "")
        self.assertEqual(json_item_type({"type": ""}), "")


class TestParseStationMetadata(unittest.TestCase):
    def test_basic_parsing(self):
        csv_data = "src_id,station_name,county,start_year,end_year\n708,Heathrow,Middlesex,2000,2020\n"
        stations = parse_station_metadata(csv_data)
        self.assertEqual(len(stations), 1)
        self.assertEqual(stations[0].src_id, 708)
        self.assertEqual(stations[0].name, "Heathrow")
        self.assertEqual(stations[0].county, "Middlesex")

    def test_empty_csv(self):
        csv_data = "src_id,station_name,county,start_year,end_year\n"
        stations = parse_station_metadata(csv_data)
        self.assertEqual(len(stations), 0)

    def test_missing_required_columns(self):
        csv_data = "name,county\nHeathrow,Middlesex\n"
        with self.assertRaises(RuntimeError):
            parse_station_metadata(csv_data)

    def test_column_name_variants(self):
        csv_data = "source_id,site_name,historic_county,year_start,year_end\n708,Heathrow,Middlesex,2000,2020\n"
        stations = parse_station_metadata(csv_data)
        self.assertEqual(len(stations), 1)
        self.assertEqual(stations[0].src_id, 708)

    def test_deduplication(self):
        csv_data = (
            "src_id,station_name,county,start_year,end_year\n"
            "708,Heathrow,Middlesex,2000,2020\n"
            "708,Heathrow,Middlesex,2000,2020\n"
        )
        stations = parse_station_metadata(csv_data)
        self.assertEqual(len(stations), 1)

    def test_sorting(self):
        csv_data = (
            "src_id,station_name,county,start_year,end_year\n"
            "708,Heathrow,Middlesex,2000,2020\n"
            "123,Test,London,1990,2010\n"
        )
        stations = parse_station_metadata(csv_data)
        self.assertEqual(len(stations), 2)
        self.assertEqual(stations[0].county, "London")
        self.assertEqual(stations[1].county, "Middlesex")

    def test_lat_lon_parsing(self):
        csv_data = "src_id,station_name,county,latitude,longitude\n708,Heathrow,Middlesex,51.47,-0.45\n"
        stations = parse_station_metadata(csv_data)
        self.assertEqual(len(stations), 1)
        self.assertEqual(stations[0].latitude, 51.47)
        self.assertEqual(stations[0].longitude, -0.45)

    def test_lat_lon_parsing_alt_headers(self):
        csv_data = "src_id,station_name,county,latitude_deg,longitude_deg\n708,Heathrow,Middlesex,51.47,-0.45\n"
        stations = parse_station_metadata(csv_data)
        self.assertEqual(len(stations), 1)
        self.assertEqual(stations[0].latitude, 51.47)
        self.assertEqual(stations[0].longitude, -0.45)

    def test_easting_northing_conversion(self):
        if COORD_TRANSFORMER is None:
            self.skipTest("pyproj not available")
        csv_data = "src_id,station_name,county,easting,northing\n708,Heathrow,Middlesex,510000,178000\n"
        stations = parse_station_metadata(csv_data)
        self.assertEqual(len(stations), 1)
        lat = stations[0].latitude
        lon = stations[0].longitude
        if lat is None or lon is None:
            self.fail("Expected lat/lon conversion from easting/northing")
        self.assertTrue(49.0 <= float(lat) <= 61.0)
        self.assertTrue(-8.0 <= float(lon) <= 2.0)

    def test_metadata_with_preamble(self):
        csv_data = (
            "BADC-CSV,1\n"
            "Conventions,G,BADC-CSV,1\n"
            "src_id,station_name,county,start_year,end_year\n"
            "708,Heathrow,Middlesex,2000,2020\n"
        )
        stations = parse_station_metadata(csv_data)
        self.assertEqual(len(stations), 1)
        self.assertEqual(stations[0].name, "Heathrow")


class TestCedaClient(unittest.TestCase):
    def test_client_creation(self):
        client = CedaClient()
        self.assertIsNone(client.token)

    def test_auth_headers_no_token(self):
        client = CedaClient()
        self.assertEqual(client._auth_headers(), {})

    def test_auth_headers_with_token(self):
        client = CedaClient()
        client.token = "test_token"
        headers = client._auth_headers()
        self.assertEqual(headers, {"Authorization": "Bearer test_token"})


class TestProfiles(unittest.TestCase):
    def test_profiles_exist(self):
        self.assertIn("Hourly weather obs", PROFILES)
        self.assertIn("Mean wind obs", PROFILES)

    def test_profile_structure(self):
        profile = PROFILES["Hourly weather obs"]
        self.assertIn("dataset_dir", profile)
        self.assertIn("meta_filename", profile)


if __name__ == "__main__":
    unittest.main()
