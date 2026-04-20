from locust import HttpUser, task, between

request_body = {
        "current_station_code": "NRW",
        "target_station_code": "LST",
        "day_of_week": 1,
        "is_weekend": 0,
        "actual_travel_time_to_next": 0,
        "hour_of_day": 11,
        "is_peak_hour": 0,
        "is_holiday": 0,
        "is_first_station": 1,
        "is_last_station": 0,
        "previous_arrival_delay": 0,
        "cumulative_delay": 0,
        "prev_delay_1": 0,
        "prev_delay_2": 0}

URL = "http://localhost:8001/journey-predict"

class load_testing_APIs(HttpUser):
    # make users wait between 1 and 5 seconds
    wait_time = between(1,5)
   
    @task
    def test_chat(self):
        payload = request_body
        with self.client.post(URL, json=payload, catch_response=True) as response:
            if response.status_code == 200:
                response.success()