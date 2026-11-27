"""Unit tests for the non-UI logic. Run:  python -m unittest discover -s tests -v"""
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import settings as S

S.DATA_DIR = Path(tempfile.mkdtemp(prefix="skyview_ut_"))
S.DB_PATH = S.DATA_DIR / "ut.db"

from tests import mock_api
from database import database as db
from services import weather_service as ws
from utils.insights import build_insights
from utils.units import Units, compass_point
from utils.validators import validate_city_name
from utils.weather_codes import icon_kind, sky_theme, get_description
from utils.timefmt import time_ago


class CoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mock_api.install()
        db.initialize_database()

    def test_validator(self):
        self.assertTrue(validate_city_name("São Paulo")[0])
        self.assertTrue(validate_city_name("St. John's")[0])
        self.assertFalse(validate_city_name("")[0])
        self.assertFalse(validate_city_name("a")[0])
        self.assertFalse(validate_city_name("123")[0])
        self.assertFalse(validate_city_name("x" * 100)[0])
        self.assertFalse(validate_city_name("<script>")[0])

    def test_units(self):
        u = Units("Fahrenheit", "mph", "inHg")
        self.assertEqual(u.temp(0), "32°F")
        self.assertEqual(u.wind_text(100), "62 mph")
        self.assertEqual(u.pressure_text(1013.25), "29.92 inHg")
        self.assertEqual(Units().temp(21.6), "22°C")
        self.assertEqual(compass_point(0), "N"); self.assertEqual(compass_point(225), "SW"); self.assertEqual(compass_point(359), "N")

    def test_weather_codes(self):
        self.assertEqual(icon_kind(0, True), "sun"); self.assertEqual(icon_kind(0, False), "moon")
        self.assertEqual(icon_kind(95), "thunder"); self.assertEqual(sky_theme(95), "storm")
        self.assertEqual(get_description(65), "Heavy rain"); self.assertEqual(get_description(12345), "Unknown")

    def test_fetch_and_parse(self):
        d = ws.fetch_weather("London", force=True)
        self.assertEqual(d.city, "London"); self.assertEqual(len(d.daily), 7)
        hours = d.next_hours(24)
        self.assertEqual(len(hours), 24)
        self.assertLessEqual(abs((hours[0].time - d.local_now).total_seconds()), 3600)
        self.assertIsNotNone(d.air_quality)
        self.assertTrue(build_insights(d, Units()))

    def test_city_not_found(self):
        with self.assertRaises(ws.CityNotFoundError):
            ws.fetch_weather("zzzzqq")

    def test_bad_payload(self):
        with self.assertRaises(ws.WeatherServiceError):
            ws.parse_weather({"location": {"name": "x"}})

    def test_offline_fallback_and_name_resolution(self):
        import requests
        d = ws.fetch_weather("Tokyo", force=True)
        db.insert_search_history("Tokyo", d.country, d.latitude, d.longitude, d.location.admin1)
        orig = ws._session.get
        def boom(*a, **k): raise requests.exceptions.ConnectionError()
        ws._session.get = boom
        ws.clear_memory_cache()
        try:
            off = ws.fetch_weather("tokyo", force=True)      # name resolved from history, data from cache
            self.assertTrue(off.offline)
            with self.assertRaises(ws.NetworkError):
                ws.fetch_weather("Atlantis")
        finally:
            ws._session.get = orig

    def test_database(self):
        self.assertTrue(db.insert_favorite_city("Foo", "Bar", 1.234567, 2.0))
        self.assertFalse(db.insert_favorite_city("Foo", "Bar", 1.234567, 2.0))
        self.assertTrue(db.is_favorite(1.234567, 2.0))
        self.assertTrue(db.remove_favorite_city(1.234567, 2.0)); self.assertFalse(db.is_favorite(1.234567, 2.0))
        self.assertTrue(db.insert_weather_history("A", 1, 1, 1, 1, 1, "x"))
        self.assertFalse(db.insert_weather_history("A", 1, 1, 1, 1, 1, "x"))     # throttled duplicate
        db.save_settings(theme="dark", wind_unit="mph", bogus="ignored")
        s = db.get_settings(); self.assertEqual((s["theme"], s["wind_unit"]), ("dark", "mph"))

    def test_time_ago(self):
        now = datetime(2026, 11, 12, 12, 0)
        self.assertEqual(time_ago("2026-11-12T11:58:00", now), "2 min ago")
        self.assertEqual(time_ago("2026-11-12T09:00:00", now), "3 h ago")
        self.assertTrue(time_ago("2026-11-11T09:00:00", now).startswith("yesterday"))


if __name__ == "__main__":
    unittest.main()
