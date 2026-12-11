#!/usr/bin/env python
"""
DWD Weather API Integration
Fetches weather data from Deutscher Wetterdienst (German Weather Service) API.
"""

import requests
import logging
import time
from datetime import datetime

# The DWD app API marks missing values with this number.
MISSING = 32767

logger = logging.getLogger(__name__)


class DWDWeatherClient:
    """Client for fetching weather data from DWD API"""

    def __init__(self, station_id=None):
        """
        Initialize DWD Weather Client

        Args:
            station_id: DWD station ID (e.g., 'G005' for a specific station)
                       If None, you need to set it via environment variable or config
        """
        self.base_url = "https://app-prod-ws.warnwetter.de/v30"
        self.station_id = station_id

        logger.info(
            f"DWD Weather Client initialized (station: {station_id or 'not set'})"
        )

    def get_station_data(self, station_id=None):
        """
        Fetch weather data for a specific station

        Args:
            station_id: DWD station ID (overrides instance station_id)

        Returns:
            dict: Weather data from the station
        """
        sid = station_id or self.station_id

        if not sid:
            raise ValueError(
                "station_id must be provided either in __init__ or get_station_data"
            )

        url = f"{self.base_url}/stationOverviewExtended"
        params = {"stationIds": sid}

        logger.info(f"Fetching weather data for station {sid}...")

        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            logger.debug(f"Received weather data: {data}")
            return data

        except requests.RequestException as e:
            logger.error(f"Failed to fetch weather data: {e}")
            raise

    def extract_weather_metrics(self, station_data):
        """
        Extract relevant weather metrics from station data

        Args:
            station_data: Raw data from DWD API

        Returns:
            dict: Extracted weather metrics with standardized keys
        """
        try:
            # The API returns data keyed by station_id
            if not isinstance(station_data, dict):
                logger.warning(f"Unexpected station data format: {station_data}")
                return self._empty_metrics()

            # Get the first station's data (e.g., 'G005')
            station_key = list(station_data.keys())[0] if station_data else None
            if not station_key:
                logger.warning("No station data found in response")
                return self._empty_metrics()

            station = station_data[station_key]

            # Extract current day data (first day in the 'days' array)
            days = station.get("days", [])
            today = days[0] if days else {}

            # Hourly series: values[i] belongs to start + i * timeStep (both in ms).
            # The first value is the start of the series, not "now".
            forecast1 = station.get("forecast1", {})
            index = self._current_index(forecast1)

            # Units of the DWD app API (github.com/bundesAPI/dwd-api, found by
            # trial and error there): temperature 0.1 °C, humidity 0.1 %,
            # surfacePressure 0.1 hPa, precipitation 0.1 mm/d, sunshine 0.1 min/d.
            # Wind is not documented; 0.1 km/h matches what the DWD app shows.
            metrics = {
                "dwd_timestamp": datetime.now().isoformat(),
                "dwd_station_id": station_key,
                "dwd_station_name": station_key,  # API doesn't provide station name here
                # Daily values from 'days' array (today)
                "dwd_temperature_min": self._scaled(today.get("temperatureMin"), 10),
                "dwd_temperature_max": self._scaled(today.get("temperatureMax"), 10),
                "dwd_wind_speed": self._scaled(today.get("windSpeed"), 10),  # km/h
                "dwd_wind_gust": self._scaled(today.get("windGust"), 10),  # km/h
                "dwd_wind_direction": self._safe_int(self._valid(today.get("windDirection"))),
                "dwd_precipitation_daily": self._scaled(today.get("precipitation"), 10),
                "dwd_sunshine_minutes": self._minutes(today.get("sunshine")),
                # Values for the current hour of the series
                "dwd_temperature_current": self._scaled(
                    self._at(forecast1.get("temperature"), index), 10
                ),
                "dwd_humidity": self._scaled(self._at(forecast1.get("humidity"), index), 10),
                "dwd_pressure": self._scaled(
                    self._at(forecast1.get("surfacePressure"), index), 10
                ),
                # Cloud cover from daily data
                "dwd_cloud_cover": None,  # Not directly available in this endpoint
            }

            logger.info(
                f"Extracted weather metrics for station {metrics['dwd_station_id']}"
            )
            logger.debug(
                f"Temperature: {metrics['dwd_temperature_current']}°C (min: {metrics['dwd_temperature_min']}, max: {metrics['dwd_temperature_max']}), "
                f"Wind: {metrics['dwd_wind_speed']} km/h, "
                f"Precipitation: {metrics['dwd_precipitation_daily']} mm"
            )

            return metrics

        except Exception as e:
            logger.error(f"Failed to extract weather metrics: {e}", exc_info=True)
            return self._empty_metrics()

    def get_weather_metrics(self, station_id=None):
        """
        Convenience method: Fetch and extract weather metrics in one call

        Args:
            station_id: DWD station ID (optional)

        Returns:
            dict: Extracted weather metrics
        """
        station_data = self.get_station_data(station_id)
        return self.extract_weather_metrics(station_data)

    @staticmethod
    def _current_index(series, now_ms=None):
        """Index of the value for the current hour in an hourly series, or None"""
        start = series.get("start")
        step = series.get("timeStep")
        if not start or not step:
            return None
        if now_ms is None:
            now_ms = time.time() * 1000
        index = int((now_ms - start) // step)
        return index if index >= 0 else None

    @staticmethod
    def _at(values, index):
        """values[index] if it exists, else None"""
        if not values or index is None or index >= len(values):
            return None
        return values[index]

    @classmethod
    def _valid(cls, value):
        """None for missing values (None or the DWD marker 32767)"""
        number = cls._safe_float(value)
        if number is None or number == MISSING:
            return None
        return value

    @classmethod
    def _scaled(cls, value, divisor):
        """value / divisor as float, None if missing"""
        number = cls._safe_float(cls._valid(value))
        return None if number is None else round(number / divisor, 2)

    @classmethod
    def _minutes(cls, value):
        """Sunshine in 0.1 min to whole minutes, None if missing"""
        number = cls._safe_float(cls._valid(value))
        return None if number is None else int(round(number / 10))

    @staticmethod
    def _safe_float(value):
        """Safely convert value to float, return None if not possible"""
        if value is None:
            return None
        try:
            return float(value)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _safe_int(value):
        """Safely convert value to int, return None if not possible"""
        if value is None:
            return None
        try:
            return int(value)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def _empty_metrics():
        """Return empty metrics dict with None values"""
        return {
            "dwd_timestamp": datetime.now().isoformat(),
            "dwd_station_id": None,
            "dwd_station_name": None,
            "dwd_temperature_min": None,
            "dwd_temperature_max": None,
            "dwd_temperature_current": None,
            "dwd_wind_speed": None,
            "dwd_wind_direction": None,
            "dwd_wind_gust": None,
            "dwd_precipitation_daily": None,
            "dwd_sunshine_minutes": None,
            "dwd_humidity": None,
            "dwd_pressure": None,
            "dwd_cloud_cover": None,
        }
