# Train Delay Predictor API (FastAPI + CatBoost + Realtime Trains Integration)

This project exposes a **FastAPI-based** REST API to predict train delays between stations using a **CatBoost regression model**, with optional live data integration via **Realtime Trains API**.

---

## Features

- Delay prediction using a trained CatBoost model
- Realtime service lookup via Realtime Trains API
- FastAPI REST endpoints

---

## Setup Instructions

### 1. See Appendix to setup Postgres

### 2. Clone the Repository

```bash
git clone <your-repository-url>
cd <your-repository-folder>\train-prediction-api
```

### 3. Create Virtual Environment
```bash
python -m venv venv
venv\Scripts\activate 
```
### 4. Configure Environment Variables
```bash
RTT_USERNAME=
RTT_API_KEY=
DATABASE_URL=
OPENAI_API_KEY=
```

### 5. Install Dependencies
```bash
pip install -r requirements.txt
```

## Run the API
```bash
uvicorn app.main:app --reload
```

The API will be available at:
http://localhost:8000

### Available Endpoints

### 1. POST /register
Create new user
```bash
{
    "username": "admin",
    "password": "supersecret123",
    "role": "admin"
}
```

Response
```bash
{
    "status": True,
    "message": "User 'admin' registered successfully"
}
```

### 2. POST /login
Authenticate the user
```bash
{
    "username": "admin",
    "password": "supersecret123",
}
```

Response
```bash
{
    "status": True,
    "message": "User 'admin' logged in successfully",
    "role": "admin"
}
```


### 3. POST /journey-predict
Accepts manual features and predicts the train delay using the CatBoost model.
 "model": "transformer" or  "model": "catboost"
```bash
{
  "model": "transformer",  
  "current_station_code": "NRW",
  "target_station_code": "COL",
  "day_of_week": 2,
  "is_weekend": 0,
  "actual_travel_time_to_next": 5.5,
  "hour_of_day": 14,
  "is_peak_hour": 1,
  "is_holiday": 0,
  "is_first_station": 1,
  "is_last_station": 0,
  "previous_arrival_delay": 0.0,
  "cumulative_delay": 0.0,
  "prev_delay_1": 0.0,
  "prev_delay_2": 0.0
}

```

Response
```bash
{
    "segment_delays": {
        "NRW->DIS": 10.084564736658752,
        "DIS->SMK": 12.048245028669324,
        "SMK->IPS": 15.553531930061554,
        "IPS->MNG": 27.78362692191574,
        "MNG->COL": 30.906990864890894
    },
    "summary": "Predicted total arrival delay from NRW to COL is 30.91 minutes."
}
```

### 4. POST /live-services/?station_code=NRW
Fetches live services from Realtime Trains based on the station code.

### 3. POST /get-contingency-plan
Accepts manual features and predicts the train delay using the CatBoost model.
```bash
{  "location": ["Colchester", "Manningtree"],  
    "type": "Partial",  
    "time": "11:15",  
    "expected_delay_minutes": 20,  
    "service_type": "running_as_booked"
}
```
```bash
{  "location": ["Colchester", "Manningtree"],  
    "type": "Partial",  
    "time": "11:15",  
    "expected_delay_minutes": 20,  
    "service_type": "stop_orders"
}

```

### Available Endpoints
Once the server is running, visit:

Interactive API Docs: http://localhost:8000/docs

OpenAPI Schema: http://localhost:8000/openapi.json




## Appendix: Setting Up PostgreSQL Locally on Windows

### 1. Install PostgreSQL

1. Download the Windows installer from the official PostgreSQL website:  
   [https://www.postgresql.org/download/windows/](https://www.postgresql.org/download/windows/)

2. Run the installer and follow these steps:
   - **Set Password:** Use `postgres` as both the **username** and **password**.
   - **Port:** Leave the default `5432`.
   - **Locale:** Leave as default.

3. Finish the installation. This will install:
   - PostgreSQL Server
   - pgAdmin (optional GUI tool)
   - Command Line Tools (`psql`)

---

### 2. Create a New Database

1. Open **SQL Shell (psql)** from the Start Menu or use cmd.
2. Press `Enter` to accept the default values when prompted:
```bash
Server [localhost]:
Database [postgres]:
Port [5432]:
Username [postgres]:
Password for user postgres: postgres
```
3. After logging in, create your database:
```bash
CREATE DATABASE ai_cw2;
```

4. Confirm the database was created:
```bash
\l
```

5. Exit
```bash
\q
```