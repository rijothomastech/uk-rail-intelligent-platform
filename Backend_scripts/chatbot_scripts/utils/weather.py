'''
This file finds the current weather from open-meteo
'''
import openmeteo_requests
import requests_cache
from retry_requests import retry

def get_weather():

    # Setup the Open-Meteo API client with cache and retry on error
    cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
    retry_session = retry(cache_session, retries = 2, backoff_factor = 0.2)
    openmeteo = openmeteo_requests.Client(session = retry_session)

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": 52.376492,
        "longitude": 1.108394,
        "daily": ["weather_code", "temperature_2m_max", "temperature_2m_min", "snowfall_sum", "precipitation_probability_max", "precipitation_hours", "wind_speed_10m_max", "wind_gusts_10m_max"],
        "models": "ukmo_seamless",
        "current": ["temperature_2m", "weather_code", "snowfall", "wind_speed_10m", "wind_direction_10m"],
        "forecast_hours": 24,
        "past_hours": 12
    }
    responses = openmeteo.weather_api(url, params=params)
    response = responses[0]

    # Current values
    current = response.Current()
    current_temperature_2m = current.Variables(0).Value()
    current_weather_code = current.Variables(1).Value()
    current_snowfall = current.Variables(2).Value()
    current_wind_speed_10m = current.Variables(3).Value()
    current_wind_direction_10m = current.Variables(4).Value()

    # Process daily data
    daily = response.Daily()
    daily_weather_code = daily.Variables(0).ValuesAsNumpy()
    daily_temperature_2m_max = daily.Variables(1).ValuesAsNumpy()
    daily_temperature_2m_min = daily.Variables(2).ValuesAsNumpy()
    daily_snowfall_sum = daily.Variables(3).ValuesAsNumpy()
    daily_precipitation_probability_max = daily.Variables(4).ValuesAsNumpy()
    daily_precipitation_hours = daily.Variables(5).ValuesAsNumpy()
    daily_wind_speed_10m_max = daily.Variables(6).ValuesAsNumpy()
    daily_wind_gusts_10m_max = daily.Variables(7).ValuesAsNumpy()

    weather = {"current" : {
                    "temp" : current_temperature_2m,
                    "code" : current_weather_code,
                    "snow" : current_snowfall,
                    "wind_speed" : current_wind_speed_10m,
                    "wind_direction" : current_wind_direction_10m},
               "daily" : {
                   "temp_min" : daily_temperature_2m_min,
                   "temp_max" : daily_temperature_2m_max,
                   "code" : daily_weather_code,
                   "snow" : daily_snowfall_sum,
                   "precip_proba" : daily_precipitation_probability_max,
                   "precip_hours" : daily_precipitation_hours,
                   "wind_speed_max" : daily_wind_speed_10m_max,
                   "wind_gusts_max" : daily_wind_gusts_10m_max
               }
    }
    
    return weather