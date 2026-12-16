"""Konstanty integrace Golemio Prostředí."""
from datetime import timedelta

DOMAIN = "golemio_environment"
BASE_URL = "https://api.golemio.cz"

CONF_API_KEY = "api_key"
CONF_STATION_ID = "station_id"
CONF_STATION_NAME = "station_name"
CONF_STATION_LAT = "station_lat"
CONF_STATION_LNG = "station_lng"
CONF_LATITUDE = "latitude"
CONF_LONGITUDE = "longitude"
CONF_SCAN_INTERVAL = "scan_interval"

# API cachuje odpověď 20 min (Cache-Control s-maxage=1200) -> výchozí 20 min, minimum 15 min.
DEFAULT_SCAN_INTERVAL_MIN = 20
MIN_SCAN_INTERVAL_MIN = 15
MAX_SCAN_INTERVAL_MIN = 240

NEAREST_STATIONS_LIMIT = 10
