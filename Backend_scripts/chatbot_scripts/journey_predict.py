'''
This deals with calling the /journey-predict API to retrieve delay 
prediction.
'''

import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv
import os
from datetime import datetime

# for reformatting month, day and time to datetime string
def reformat_dt(month, day, time):
    months = {'january': 1, 'february': 2, 'march': 3, 'april': 4,
    'may': 5, 'june': 6, 'july': 7, 'august': 8,
    'september': 9, 'october': 10, 'november': 11, 'december': 12}
    month = month.lower()
    m = months.get(month)
    hour, min, sec = map(int, time.split(":"))
    dt = datetime(2025, m, day, hour, min, sec)    
    return dt

# function calling the API
def predict_journey(query):

    load_dotenv(dotenv_path='Backend_scripts\chatbot_scripts\.env')
    URL = os.getenv("URL_PREDICTION")
    
    current_station = query["info"]["current_station_code"]
    target_Station = query["info"]["destination_code"]
    origin_station = query["info"]["origin_code"]
    
    # reformat query structure to give datetime
    dateTime = reformat_dt(query["info"]["month_out"],
                           query["info"]["day_out"],
                           query["info"]["time_out"])
    
    # get day of the week as int
    day = dateTime.weekday()

    # get hour
    hour = dateTime.hour
    
    # if weekend = 1 else = 0
    if day == 0 or day == 6:
        weekend = 1
    else:
        weekend = 0
    
    # is peak hour or not?
    peak_times = [5,6,7,8,9,16,17,19]
    for h in peak_times:
        if hour == h:
            peak_hour = 1
        else:
            peak_hour = 0
    
    # find out if the current station is origin
    if current_station == origin_station:
        is_first = 1
    else:
        is_first = 0
        
    # find out if the current station is the destination
    if current_station == target_Station:
        is_last = 1
    else:
        is_last = 0
    
    # get cumulative delay
    try:
        cumulative_delay = int(query["info"]["current_delay"])
    except:
        cumulative_delay = int(query["info"]["current_delay"].split()[0])

    request_body = {
        "model": "catboost",
        "current_station_code": current_station,
        "target_station_code": target_Station,
        "day_of_week": day,
        "is_weekend": weekend,
        "actual_travel_time_to_next": 0,
        "hour_of_day": hour,
        "is_peak_hour": peak_hour,
        "is_holiday": 0,
        "is_first_station": is_first,
        "is_last_station": is_last,
        "previous_arrival_delay": 0,
        "cumulative_delay": cumulative_delay,
        "prev_delay_1": 0,
        "prev_delay_2": 0
    }
    
    response = requests.post(URL, json=request_body)
    status = response.status_code
    resp = response.json()

    if status == 200:
        if "segment_delays" in resp:
            segments = "".join(f"{k}: {v}\n" for k, v in resp["segment_delays"].items())
        else:
            segments = "Sorry, there is no segmentwise information available"
            
        output = f'''
{resp["summary"]}
{segments}
'''
    else:
        output = resp['detail']
    
    return output

# ==== Tests used during development === #

# test_query = {'action': 'train_delay',
#               'info': {
#                 'month_out': 'June',
#                 'day_out': 5,
#                 'time_out': '18:00:00',
#                 'origin': 'norwich',
#                 'destination': 'london liverpool street',
#                 'current_station' : 'diss',
#                 'current_station_code' : 'DIS',
#                 'origin_code': 'NRW',
#                 'destination_code': 'LST',
#                 'current_delay' : '20 mins'}}
# test_2 = {'action': 'train_delay',
# 'info': {'month_out': 'May',
# 'day_out': 11,
# 'time_out': '15:00:00',
# 'origin': 'norwich',
# 'destination': 'london liverpool street',
# 'current_station': 'diss',
# 'current_delay': 28,
# 'origin_code': 'NRW',
# 'destination_code': 'LST',
# 'current_station_code': 'DIS'}}

# test_3 = {'action': 'train_delay',
# 'info': 
#     {'month_out': 'May',
#      'day_out': 11,
#      'time_out': '14:00:00',
#      'origin': 'london liverpool street',
#      'destination': 'norwich',
#      'current_station': 'colchester',
#      'current_delay': 45,
#      'origin_code': 'LST',
#      'destination_code': 'NRW',
#      'current_station_code': 'COL'}}
# predict_journey(test_3)