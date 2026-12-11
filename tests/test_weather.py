"""Unit conversion and current-hour lookup for the DWD app API.

Run: python -m unittest discover -s tests
"""

import unittest
from unittest import mock

from wolf_smartset.weather import DWDWeatherClient

HOUR = 3_600_000
START = 1_765_000_000_000  # ms


def station(**overrides):
    data = {
        "forecast1": {
            "start": START,
            "timeStep": HOUR,
            "temperature": [17, 25, 33, 41],  # 1.7, 2.5, 3.3, 4.1 °C
            "humidity": [931, 900, 880, 860],
            "surfacePressure": [10154, 10150, 10146, 10140],
        },
        "days": [
            {
                "temperatureMin": 8,
                "temperatureMax": 49,
                "windSpeed": 204,
                "windGust": 389,
                "windDirection": 240,
                "precipitation": 25,
                "sunshine": 590,
            }
        ],
    }
    data.update(overrides)
    return {"E438": data}


class ExtractTest(unittest.TestCase):
    def extract(self, now_ms, data=None):
        with mock.patch("wolf_smartset.weather.time.time", return_value=now_ms / 1000):
            return DWDWeatherClient("E438").extract_weather_metrics(data or station())

    def test_current_hour_not_first_value(self):
        metrics = self.extract(START + 2 * HOUR + 10 * 60_000)  # 02:10 into the series
        self.assertEqual(metrics["dwd_temperature_current"], 3.3)
        self.assertEqual(metrics["dwd_humidity"], 88.0)
        self.assertEqual(metrics["dwd_pressure"], 1014.6)

    def test_units(self):
        metrics = self.extract(START)
        self.assertEqual(metrics["dwd_pressure"], 1015.4)  # 0.1 hPa
        self.assertEqual(metrics["dwd_sunshine_minutes"], 59)  # 0.1 min
        self.assertEqual(metrics["dwd_wind_speed"], 20.4)  # km/h
        self.assertEqual(metrics["dwd_wind_gust"], 38.9)
        self.assertEqual(metrics["dwd_precipitation_daily"], 2.5)
        self.assertEqual(metrics["dwd_temperature_min"], 0.8)

    def test_outside_series_and_missing_marker(self):
        self.assertIsNone(self.extract(START - HOUR)["dwd_temperature_current"])
        self.assertIsNone(self.extract(START + 10 * HOUR)["dwd_temperature_current"])
        data = station()
        data["E438"]["days"][0]["windGust"] = 32767
        self.assertIsNone(self.extract(START, data)["dwd_wind_gust"])


if __name__ == "__main__":
    unittest.main()
