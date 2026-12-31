from datetime import timedelta

from homeassistant.components.weather import WeatherEntity, WeatherEntityFeature
from homeassistant.util import dt

from . import Thing, mine


class Weather(Thing, WeatherEntity):
    _attr_native_temperature_unit, _attr_native_wind_speed_unit, _attr_native_precipitation_unit = '°C', 'm/s', 'mm'
    _attr_supported_features = WeatherEntityFeature.FORECAST_HOURLY | WeatherEntityFeature.FORECAST_DAILY
    _attr_condition, _attr_native_temperature, _attr_native_wind_speed, _attr_cloud_coverage = 'partlycloudy', 8, 3, 40

    async def async_forecast_hourly(self):
        t = dt.utcnow().replace(minute=0, second=0, microsecond=0)
        return [{'datetime': (t + timedelta(hours=i)).isoformat(), 'condition': 'partlycloudy' if i % 7 else 'cloudy', 'native_temperature': 8 - abs(i % 24 - 12) / 4, 'native_precipitation': 0} for i in range(36)]

    async def async_forecast_daily(self):
        t = dt.utcnow().replace(hour=12, minute=0, second=0, microsecond=0)
        return [{'datetime': (t + timedelta(days=i)).isoformat(), 'condition': ('partlycloudy', 'sunny', 'rainy', 'cloudy', 'sunny')[i], 'native_temperature': 8 + i % 3, 'native_templow': 3, 'native_precipitation': 4 if i == 2 else 0} for i in range(5)]


async def async_setup_platform(hass, config, add, info=None):
    add([Weather('weather.demo_home', None, {'friendly_name': 'Weather'})])
