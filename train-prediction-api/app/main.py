# app.py

import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
from typing import Dict, Literal
from fastapi import FastAPI, HTTPException, Query, Depends
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pandas as pd
import joblib
import re
import logging
import requests
import numpy as np
import faiss
import json
from typing import List
from datetime import datetime, timedelta
from requests.auth import HTTPBasicAuth
from difflib import get_close_matches
from openai import OpenAI
import os
from dotenv import load_dotenv
from app.db import User, UserCreate, UserLogin, get_db, hash_password, verify_password
from pathlib import Path
import torch
import torch.nn as nn

app = FastAPI()

# Load environment variables
load_dotenv()
RTT_USERNAME = os.getenv("RTT_USERNAME")
RTT_API_KEY = os.getenv("RTT_API_KEY")
OPEN_API_KEY = os.getenv("OPEN_API_KEY")
client = OpenAI(api_key=OPEN_API_KEY)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- load CatBoost ---
cat_model = joblib.load("catboost_model.pkl")

# --- load Transformer metadata + model ---
metadata = json.loads(Path("transformer_metadata.json").read_text())
max_len = metadata["max_len"]
feature_names = metadata["feature_names"]

class TransformerDelayModel(nn.Module):
    def __init__(self, input_dim, d_model=64, nhead=4, num_layers=2, dropout=0.1):
        super().__init__()
        self.input_fc = nn.Linear(input_dim, d_model)
        self.pos_enc = nn.Parameter(torch.randn(1, max_len, d_model))
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model, nhead=nhead, dropout=dropout, batch_first=True
        )
        self.encoder = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)
        self.output_fc = nn.Linear(d_model, 1)

    def forward(self, x):
        x = self.input_fc(x) + self.pos_enc[:, : x.size(1), :]
        x = self.encoder(x)
        return self.output_fc(x).squeeze(-1)

transformer = TransformerDelayModel(input_dim=len(feature_names))
transformer.load_state_dict(torch.load("transformer_delay_model.pt", map_location="cpu"))
transformer.eval()


# --- Request schema ---
class DelayRequest(BaseModel):
    model: Literal["catboost", "transformer"]
    current_station_code: str
    target_station_code: str
    day_of_week: int
    is_weekend: int
    actual_travel_time_to_next: float
    hour_of_day: int
    is_peak_hour: int
    is_holiday: int
    is_first_station: int
    is_last_station: int
    previous_arrival_delay: float
    cumulative_delay: float
    prev_delay_1: float
    prev_delay_2: float

# --- Response schema ---
class JourneyDelayResponse(BaseModel):
    segment_delays: Dict[str, float]
    summary: str

station_sequence = ["NRW", "DIS", "SMK", "IPS", "MNG", "COL", "SRA", "CHE", "LST"]
station_index_map = {code: idx for idx, code in enumerate(station_sequence)}


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/register")
def register_user(user: UserCreate, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.username == user.username).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already registered")

    hashed_password = hash_password(user.password)
    db_user = User(username=user.username, password=hashed_password, role=user.role)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return {"status": True, "message": f"User '{user.username}' registered successfully"}

@app.post("/login")
def login_user(user: UserLogin, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.username == user.username).first()
    if not db_user or not verify_password(user.password, db_user.password):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    return {"status": True, "message": f"User '{db_user.username}' logged in successfully", "role": db_user.role}

@app.post("/journey-predict", response_model=JourneyDelayResponse)
def predict_journey_delay(request: DelayRequest):
    try:
        if not request.current_station_code or not request.target_station_code:
                    raise HTTPException(status_code=400, detail="Both current_station_code and target_station_code are required")

        try:
            start_index = station_sequence.index(request.current_station_code)
            end_index = station_sequence.index(request.target_station_code)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid station codes in route")

            # determine forward or backward routing
        if start_index < end_index:
            path = station_sequence[start_index: end_index + 1]
        else:
            # reverse the slice if they asked backwards
            path = station_sequence[end_index: start_index + 1][::-1]
        delays = {}
        current_delay = request.previous_arrival_delay

        for i in range(len(path) - 1):
            curr, nxt = path[i], path[i + 1]
            station_idx = float(station_index_map[curr])
            station_day_inter = station_idx * request.day_of_week

            input_dict = {
                "day_of_week": request.day_of_week,
                "is_weekend": request.is_weekend,
                "actual_travel_time_to_next": request.actual_travel_time_to_next,
                "hour_of_day": request.hour_of_day,
                "is_peak_hour": request.is_peak_hour,
                "is_holiday": request.is_holiday,
                "station_index": station_idx,
                "is_first_station": 1 if i == 0 else 0,
                "is_last_station": 1 if i == len(path) - 2 else 0,
                "previous_arrival_delay": current_delay,
                "cumulative_delay": current_delay,
                "prev_delay_1": request.prev_delay_1 if i > 0 else current_delay,
                "prev_delay_2": request.prev_delay_2 if i > 1 else 0.0,
                "station_day_interaction": station_day_inter,
            }
            df = pd.DataFrame([input_dict])

            if request.model == "catboost":
                pred = cat_model.predict(df)[0]

            else:  # transformer
                x = df[feature_names].values  # shape (1, input_dim)
                x_pad = np.zeros((max_len, len(feature_names)), dtype=float)
                x_pad[-1] = x  # last step
                xt = torch.tensor(x_pad[None], dtype=torch.float32)  # (1, max_len, dim)
                with torch.no_grad():
                    seq_out = transformer(xt).numpy().flatten()
                pred = float(seq_out[-1])

            delays[f"{curr}->{nxt}"] = float(pred)
            current_delay = pred
    except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    summary = (
        f"Predicted additional delay from {request.current_station_code} "
        f"to {request.target_station_code} is {round(current_delay,2)} minutes."
    )
    return JourneyDelayResponse(segment_delays=delays, summary=summary)

# Live train services lookup
@app.get("/live-services/")
def get_live_services(station_code: str = Query(..., description="CRS station code like 'NRW' for Norwich")):
    try:
        url = f"https://api.rtt.io/api/v1/json/search/{station_code}"
        response = requests.get(url, auth=HTTPBasicAuth(RTT_USERNAME, RTT_API_KEY), verify=False)
        if response.status_code == 200:
            return response.json()
        else:
            raise HTTPException(status_code=response.status_code, detail=response.text)
    except Exception as e:
        logger.error(str(e))
        raise HTTPException(status_code=500, detail=str(e))

## -----------TRAIN CONTIGENCY----------
# ----------- Input Model -----------
class ContingencyRequest(BaseModel):
    location: List[str]
    type: str
    time: str
    expected_delay_minutes: int
    service_type: str


# Load FAISS index and metadata for D3 contingency
with open("json/faiss_d3_metadata.json") as f:
    meta_d3 = json.load(f)
d3_embeddings = np.load("json/faiss_d3_embeddings.npy")
faiss.normalize_L2(d3_embeddings)
index_d3 = faiss.IndexFlatIP(d3_embeddings.shape[1])
index_d3.add(d3_embeddings)

with open("json/faiss_d2_metadata.json") as f:
    meta_d2 = json.load(f)
d2_embeddings = np.load("json/faiss_d2_embeddings.npy")
faiss.normalize_L2(d2_embeddings)
index_d2 = faiss.IndexFlatIP(d2_embeddings.shape[1])
index_d2.add(d2_embeddings)

# Load live station and contingency data
with open("output/structured_d3_contingencies.json") as f:
    contingency_data = json.load(f)

with open("json/livst-nrch-list.json") as f:
    livst_nrch_data = json.load(f)

with open("json/filtered_stations.json") as f:
    station_info = json.load(f)

# Embedding helper
def get_embedding(text: str) -> np.ndarray:
    response = client.embeddings.create(model="text-embedding-3-small", input=[text])
    emb = np.array(response.data[0].embedding, dtype=np.float32)
    faiss.normalize_L2(emb.reshape(1, -1))
    return emb.reshape(1, -1)

# FAISS search
def search_faiss_d3(query_text: str, top_k: int = 5):
    query_vec = get_embedding(query_text)
    distances, indices = index_d3.search(query_vec, top_k)
    results = []
    for i, dist in zip(indices[0], distances[0]):
        results.append({"text": meta_d3[i]["text"], "score": float(dist)})
    return results

# Parsing metadata text
def parse_metadata_text(text: str) -> dict:
    parsed = {}
    for line in text.splitlines():
        if ':' in line:
            key, val = line.split(':', 1)
            parsed[key.strip().lower()] = val.strip()
    return parsed

def parse_schedule_time(t: str) -> datetime:
    if not t:
        return None
    has_half = t.endswith("H")
    t = t.rstrip("H")
    try:
        dt = datetime.strptime(t, "%H%M")
        if has_half:
            dt += timedelta(seconds=30)
        return dt
    except ValueError:
        return None

def classify_time_period(time_str: str):
    t = datetime.strptime(time_str, "%H:%M").time()
    if t >= datetime.strptime("06:00", "%H:%M").time() and t <= datetime.strptime("09:59", "%H:%M").time():
        return "AM_PEAK"
    elif t >= datetime.strptime("16:00", "%H:%M").time() and t <= datetime.strptime("19:00", "%H:%M").time():
        return "PM_PEAK"
    else:
        return "OFF_PEAK"

def extract_stations_from_sections(sections: List[str]) -> List[str]:
    """Extract and normalize station names from section strings."""
    seen = set()
    for section in sections:
        parts = re.split(r"[&/;\-]", section.lower())
        for part in parts:
            name = part.strip()
            if name:
                seen.add(name)
    return list(seen)

def station_match(station: str, available_stations: List[str]) -> bool:
    matches = get_close_matches(station.lower(), available_stations, n=1, cutoff=0.6)
    if not matches:
        print(f"[DEBUG] No match for '{station}' in {available_stations}")
    return bool(matches)

def get_acronym(station_name):
    for s in station_info:
        if station_name.lower() in [s["name"].lower(), s.get("alpha3", "").lower()]:
            return s.get("acronym")
    return None

def fill_customer_message_placeholders(
    cm: dict,
    request: ContingencyRequest
) -> dict:
    import re
    from datetime import datetime, timedelta

    now_str   = datetime.now().strftime("%H:%M")
    reopen_dt = (datetime.now() + timedelta(minutes=request.expected_delay_minutes)).strftime("%H:%M")

    out = cm.copy()
    # timestamp
    out["timestamp"] = now_str

    # status_summary - first xxx -> type, reopen at xxx -> reopen_dt
    status = out.get("status_summary", "")
    status = re.sub(r"\bxxx\b", request.type, status, count=1, flags=re.IGNORECASE)
    status = re.sub(r"(reopen at )xxx", lambda m: m.group(1) + reopen_dt, status, flags=re.IGNORECASE)
    out["status_summary"] = status

    # service_note - replace xx:xx with reopen_dt
    note = out.get("service_note", "")
    out["service_note"] = note.replace("xx:xx", reopen_dt)

    return out

def map_period_tag_to_plan(period_tag: str) -> str:
    # period_tag is one of AM_PEAK / PM_PEAK / OFF_PEAK
    return {
        "AM_PEAK":   "MORNING DEPARTURES",
        "PM_PEAK":   "AFTERNOON DEPARTURES",
        "OFF_PEAK":  "OTHER"
    }[period_tag]

# Main handler

def handle_running_as_booked(request):
    if len(request.location) != 2:
        raise HTTPException(status_code=400, detail="Location must include two stations")

    sta, stb = request.location
    # if the second station is Norwich, use Trowse in the FAISS query instead
    query_stb = "Trowse" if stb.strip().lower() == "norwich" else stb

    query = f"{request.type} blockage between {sta} and {query_stb}"
    results = search_faiss_d3(query)

    match_locations = [sta.lower(), query_stb.lower()]
    matched_plan = None
    for result in results:
        parsed = parse_metadata_text(result["text"])
        raw_section = parsed.get("affected_section", "")
        extracted_stations = [x.strip().lower() for x in re.split(r"[;/&]", raw_section)]
        extracted_stations = list(set(filter(None, extracted_stations)))

        if parsed.get("type", "").lower() == request.type.lower() and all(
                station_match(station, extracted_stations) for station in match_locations):
            matched_plan = parsed
            break

    if not matched_plan:
        raise HTTPException(status_code=404, detail="No matching contingency found for given location and type.")

    acronym = next((s["acronym"] for s in station_info if s["name"].lower() == request.location[0].lower()), None)
    if not acronym:
        raise HTTPException(status_code=404, detail=f"Station acronym not found for {request.location[0]}")

    request_time = datetime.strptime(request.time, "%H:%M")
    delay_cutoff = request_time + timedelta(minutes=request.expected_delay_minutes)
    cutoff_time = datetime.strptime("01:33", "%H:%M")
    if cutoff_time <= delay_cutoff:
        cutoff_time += timedelta(days=1)

    trains_by_peak = {"AM_PEAK": [], "PM_PEAK": [], "OFF_PEAK": []}
    for train in livst_nrch_data:
        train_uid = train["JsonScheduleV1"]["CIF_train_uid"]
        signalling_id = train["JsonScheduleV1"]["schedule_segment"].get("signalling_id")
        locations = train["JsonScheduleV1"]["schedule_segment"].get("schedule_location", [])

        for loc in locations:
            if loc.get("tiploc_code") == acronym:
                arr_time_raw = loc.get("arrival") or loc.get("pass") or loc.get("departure")
                arr_time = parse_schedule_time(arr_time_raw)
                if not arr_time:
                    continue
                if arr_time < delay_cutoff:
                    arr_time += timedelta(days=1)
                if delay_cutoff <= arr_time <= cutoff_time:
                    classified_peak = classify_time_period(arr_time.strftime("%H:%M"))
                    trains_by_peak[classified_peak].append({
                        "train_uid": train_uid,
                        "signalling_id": signalling_id,
                        "arrival_time": arr_time.strftime("%H:%M"),
                        "at": acronym
                    })
                    break

    updated_schedule = {"AM_PEAK": None, "PM_PEAK": None, "OFF_PEAK": None}
    for period in ["AM_PEAK", "PM_PEAK", "OFF_PEAK"]:
        delay_string = "All: Greater Anglia services that are unaffected by this incident"
        delay_hours = 0

        peak_block = matched_plan.get("service_schedule > running_as_booked", {})
        if isinstance(peak_block, dict):
            ga_services = peak_block.get(period, {})
            if isinstance(ga_services, str):
                delay_string = ga_services
            elif isinstance(ga_services, dict):
                delay_string = ga_services.get("note", delay_string)

        match = re.match(r"^\s*(\d+)\s+per\s+hour", delay_string.strip().lower())
        if match:
            delay_hours = int(match.group(1))

        adjusted_trains = []
        for t in trains_by_peak[period]:
            original_time = datetime.strptime(t["arrival_time"], "%H:%M")
            updated_time = original_time + timedelta(hours=delay_hours)
            adjusted_trains.append({
                "train_uid": t["train_uid"],
                "signalling_id": t["signalling_id"],
                "original_arrival_time": t["arrival_time"],
                "updated_arrival_time": updated_time.strftime("%H:%M"),
                "at": t["at"]
            })

        updated_schedule[period] = {
            "Greater Anglia G/E Services": {
                "note": delay_string,
                "train_uids": adjusted_trains
            }
        }

    raw_cm = matched_plan.get("electronic_information > greater_anglia", None)
    if raw_cm is None:
        raise HTTPException(500, "No customer_message found")

    # If it’s a string, parse it
    if isinstance(raw_cm, str):
        try:
            cust = json.loads(raw_cm)
        except json.JSONDecodeError:
            raise HTTPException(500, "Unable to parse customer_message JSON")
    elif isinstance(raw_cm, dict):
        cust = raw_cm
    else:
        raise HTTPException(500, "Invalid customer_message format")

    # Fill in the placeholders
    cust_filled = fill_customer_message_placeholders(cust, request)

    return {
        "status": "success",
        "contingency_code": matched_plan.get("contingency_code"),
        "title": matched_plan.get("title"),
        "affected_section": matched_plan.get("affected_section"),
        "expected_delay": f"Up to {request.expected_delay_minutes} minutes",
        "running_as_booked": updated_schedule,
        "amended_services": matched_plan.get("amended_services"),
        "alternative_transport": matched_plan.get("alternative_transport", []),
        "customer_message": cust_filled
    }


def handle_amended_services(request):

    # Validate input
    if len(request.location) != 2:
        raise HTTPException(400, "Location must include two stations")


    sta, stb = request.location
    # if the second station is Norwich, use Trowse in the FAISS query instead
    query_stb = "Trowse" if stb.strip().lower() == "norwich" else stb
    # Semantic FAISS search for the right plan
    query = f"{request.type} blockage between {sta} and {query_stb}"
    print(query)
    results = search_faiss_d3(query)

    match_locations = [sta.lower(), query_stb.lower()]
    matched_plan = None
    for r in results:
        meta = parse_metadata_text(r["text"])
        stations = {
            s.strip().lower()
            for s in re.split(r"[;/&]", meta.get("affected_section",""))
            if s.strip()
        }
        if (meta.get("type","").lower() == request.type.lower()
            and all(loc.lower() in stations for loc in match_locations)):
            matched_plan = meta
            break
    if not matched_plan:
        raise HTTPException(404, "No matching contingency found.")

    # Resolve station acronym
    acronym = next(
        (s["acronym"] for s in station_info
         if request.location[0].lower() in {s["name"].lower(), s.get("alpha3","").lower()}),
        None
    )
    if not acronym:
        raise HTTPException(404, f"Acronym not found for {request.location[0]}")

    # Parse request times
    req_time   = datetime.strptime(request.time, "%H:%M")
    window_end = req_time + timedelta(minutes=request.expected_delay_minutes)

    # Load and parse amended_services JSON
    try:
        block = json.loads(matched_plan.get("service_schedule > amended_services","{}"))
    except:
        block = {}
    delay_hours = 0
    for peak_block in block.values():
        for v in peak_block.values():
            if isinstance(v, list) and v and "per hour" in v[0].lower():
                m = re.match(r"(\d+)\s+per\s+hour", v[0].lower())
                if m:
                    delay_hours = int(m.group(1))
                break
        if delay_hours:
            break

    # Gather all trains at/after req_time
    station_trains = []
    for tr in livst_nrch_data:
        uid = tr["JsonScheduleV1"].get("CIF_train_uid")
        seg = tr["JsonScheduleV1"].get("schedule_segment", {})
        head = seg.get("CIF_headcode") or uid
        sig = seg.get("signalling_id")
        for loc in seg.get("schedule_location", []):
            if loc.get("tiploc_code") != acronym:
                continue
            atime = parse_schedule_time(
                loc.get("arrival") or loc.get("pass") or loc.get("departure")
            )
            if not atime or atime < req_time:
                continue
            station_trains.append({
                "uid": uid,
                "headcode": head,
                "sig": sig,
                "time": atime
            })
            break
    station_trains.sort(key=lambda x: x["time"])

    # Split into in-window vs post-window
    in_window   = [t for t in station_trains if t["time"] < window_end]
    post_window = [t for t in station_trains if t["time"] >= window_end]

    # Single-pass skip/pick over in_window
    picked    = []
    cancelled = []
    next_allowed = req_time
    for t in in_window:
        if t["time"] >= next_allowed:
            picked.append(t)
            next_allowed = t["time"] + timedelta(hours=delay_hours)
        else:
            cancelled.append(t)

    # Dedupe cancelled by UID
    unique_cancelled = []
    seen_c = set()
    for t in cancelled:
        if t["uid"] not in seen_c:
            unique_cancelled.append(t)
            seen_c.add(t["uid"])

    # Combine picked + post_window, then dedupe final
    final = []
    seen_f = set()
    for t in picked + post_window:
        if t["uid"] not in seen_f:
            final.append(t)
            seen_f.add(t["uid"])

    # Group final trains by peak
    result = {"AM_PEAK": [], "PM_PEAK": [], "OFF_PEAK": []}
    for t in final:
        peak = classify_time_period(t["time"].strftime("%H:%M"))
        result[peak].append({
            "train_uid": t["uid"],
            "cif_headcode": t.get("headcode"),
            "signalling_id": t["sig"],
            "arrival_time": t["time"].strftime("%H:%M"),
            "at": acronym
        })

        # Extract “Special Stop Orders” cancellations from D2
        # Build a semantic query for the Special Stop Orders section
    stop_query = f"GE Main line Services ({classify_time_period(request.time).replace('_', ' ')}) Special Stop Orders"

    raw_results = search_faiss_d2(stop_query, top_k=70)

    # Build a case‐insensitive regex for the current peak period
    peak = classify_time_period(request.time).replace("_", " ")
    pattern = re.compile(rf"\b{re.escape(peak)}\b", re.IGNORECASE)

    # Filter + extract segments from each matching entry
    d2_results = []
    for r in raw_results:
        if not pattern.search(r["text"]):
            continue

        parts = [p.strip() for p in r["text"].split("|")]
        if len(parts) < 4:
            continue

        # Clean up segment_1 and segment_2
        segment_1 = re.sub(r'(?i)^row:\s*', "", parts[2])
        segment_2 = f"Call additionally at {parts[3]}"

        # Skip any entries where segment_1 has no digit
        if not re.search(r"\d", segment_1):
            continue

        # Append only the two segments
        d2_results.append({
            "segment_1": segment_1,
            "segment_2": segment_2
        })

    # Return structured JSON
    return {
        "status": "success",
        "contingency_code": matched_plan.get("contingency_code"),
        "title": matched_plan.get("title"),
        "affected_section": matched_plan.get("affected_section"),
        "cancelled_trains": [
            {
                "train_uid": t["uid"],
                "cif_headcode": t.get("headcode"),
                "arrival_time": t["time"].strftime("%H:%M")
            }
            for t in unique_cancelled
        ],
        "amended_services": result,
        "stop_order_cancellations": d2_results
    }

def handle_stop_orders(request):
    # Validate input
    if len(request.location) != 2:
        raise HTTPException(400, "Location must include two stations")

    # Build semantic query for D2
    peak = classify_time_period(request.time).replace("_", " ")
    stop_query = (
        f"GE Main line Services ({peak}) Special Stop Orders "
        f"{request.location[0]} {request.location[1]}"
    )
    raw_results = search_faiss_d2(stop_query, top_k=70)

    # Case‐insensitive peak filter
    pattern = re.compile(rf"\b{re.escape(peak)}\b", re.IGNORECASE)

    d2_results = []
    for r in raw_results:
        text = r["text"]
        if not pattern.search(text):
            continue

        parts = [p.strip() for p in text.split("|")]
        pipe_count = text.count("|")

        # If exactly 6 pipes, use 4 & 5 for seg1, 6 & 7 for seg2
        if pipe_count == 6 and len(parts) >= 7:
            segment_1 = ", ".join(parts[3:5])
            segment_2 = ", ".join(parts[5:7])

        # Otherwise fallback to Row vs Call logic
        elif len(parts) >= 4:
            segment_1 = re.sub(r'(?i)^row:\s*', "", parts[2])
            segment_2 = f"Call additionally at {parts[3]}"

        else:
            continue

        # Skip if no digit in segment_1
        if not re.search(r"\d", segment_1):
            continue

        d2_results.append({
            "segment_1": segment_1,
            "segment_2": segment_2
        })

    # Return only the cleaned segments
    return {
        "status": "success",
        "stop_orders": d2_results
    }



def handle_unit_shortages(request):
    # Validate input
    if len(request.location) != 2:
        raise HTTPException(400, "Location must include two stations")

    # Initial D2 query for Unit Shortages (Colchester CS)
    peak = classify_time_period(request.time).replace("_", " ")
    base_query = (
        f"Instructions for Unit Shortages | "
        f"{request.location[0]} {request.location[1]} | {peak} Peak"
    )
    raw = search_faiss_d2(base_query, top_k=50)

    table_re = re.compile(r"Instructions for Unit Shortages", re.IGNORECASE)
    entries = []
    for r in raw:
        txt = r["text"]
        if not table_re.search(txt):
            continue
        parts = [p.strip() for p in txt.split("|")]
        if len(parts) < 5:
            continue

        loc     = re.sub(r'(?i)^row:\s*', "", parts[2])
        qty     = parts[3]
        call    = parts[4]
        note    = parts[5] if len(parts) > 5 else ""
        if not re.search(r"\d", qty):
            continue

        entries.append({
            "location": loc,
            "unit_quantity": qty,
            "service_call": call,
            "note": note
        })

    # Keep only Colchester CS
    entries = [e for e in entries if e["location"].lower() == "colchester cs"]

    # Now pull in the “stepping up LHCS sets at Norwich” rows
    extra_query = "Instructions for stepping up LHCS sets at Norwich"
    extra_raw   = search_faiss_d2(extra_query, top_k=10)

    # Regex to confirm we’re in the correct table
    step_re = re.compile(r"stepping up LHCS sets at Norwich", re.IGNORECASE)

    # We expect two rows - parse both
    for r in extra_raw:
        txt = r["text"]
        if not step_re.search(txt):
            continue
        parts = [p.strip() for p in txt.split("|")]
        # must have at least 4 segments ..., Row:X, Y
        if len(parts) < 4:
            continue

        # strip “Row:” and join the two segments
        seg1 = re.sub(r'(?i)^row:\s*', "", parts[2])
        seg2 = parts[3]
        combined = f"{seg1}, {seg2}".strip()

        entries.append({
            "location": "Norwich",
            "unit_quantity": None,
            "service_call": combined,
            "note": ""
        })



    return {
        "status": "success",
        "unit_shortages": entries
    }

    # Filter to only Colchester CS
    entries = [e for e in entries if e["location"].lower() == "colchester cs"]

    # Perform two extra searches and append their parsed entries
    for extra in ("Norwich Crown Point LHCS", "Norwich Crown Point DMU fleet"):
        extra_query = f"Instructions for Unit Shortages | {extra}"
        extra_raw = search_faiss_d2(extra_query, top_k=1)
        for r in extra_raw:
            txt = r["text"]
            if not table_re.search(txt):
                continue
            parts = [p.strip() for p in txt.split("|")]
            if len(parts) < 5:
                continue

            loc2     = re.sub(r'(?i)^row:\s*', "", parts[2])
            qty2     = parts[3]
            call2    = parts[4]
            note2    = parts[5] if len(parts) > 5 else ""
            if not re.search(r"\d", qty2):
                continue

            entries.append({
                "location": loc2,
                "unit_quantity": qty2,
                "service_call": call2,
                "note": note2
            })

    return {
        "status": "success",
        "unit_shortages": entries
    }

def handle_special_table(request: ContingencyRequest):
    # Validate input
    if len(request.location) != 2:
        raise HTTPException(400, "Location must include two stations")

    loc0, loc1 = request.location
    peak = classify_time_period(request.time).replace("_", " ")

    # Compute threshold: request.time + expected_delay_minutes
    req_dt    = datetime.strptime(request.time, "%H:%M")
    threshold = req_dt + timedelta(minutes=request.expected_delay_minutes)

    # Decide which table & response key
    st = request.service_type.lower()
    if "golden" in st:
        table_name, response_key = "Golden Services", "golden_services"
    elif "heavy loading" in st:
        table_name, response_key = "Known Heavy Loadings", "known_heavy_loadings"
    else:
        raise HTTPException(400, f"Unsupported special table: {request.service_type}")

    # Semantic query
    query = f"Table: {table_name} | {loc0} {loc1} | {peak} Peak"
    raw_results = search_faiss_d2(query, top_k=50)

    # Filter & parse into entries
    table_re = re.compile(re.escape(table_name), re.IGNORECASE)
    time_re  = re.compile(r"\b(\d{1,2}[.:]\d{2})\b")
    entries = []

    for r in raw_results:
        txt = r["text"]
        if not table_re.search(txt):
            continue
        if re.search(r"\bCambridge\b", txt, re.IGNORECASE):
            continue

        parts = [p.strip() for p in txt.split("|")]
        if len(parts) < 4:
            continue

        main   = re.sub(r'(?i)^row:\s*', "", parts[2])
        detail = parts[3]

        if not re.search(r"\d", main) \
           or re.search(r"\bCambridge\b", main, re.IGNORECASE) \
           or re.search(r"\bCambridge\b", detail, re.IGNORECASE):
            continue

        entries.append({
            "item":        main,
            "detail":      detail,
            "raw_text":    txt,
            "match_score": r.get("score"),
            "source_id":   r.get("source")
        })

    # Second pass - filter by detail-time >= threshold
    final = []
    for e in entries:
        m = time_re.search(e["detail"])
        if not m:
            continue
        hh_mm = m.group(1).replace(".", ":")
        hour, minute = map(int, hh_mm.split(":"))
        # build dt on same date as req_dt
        dt = req_dt.replace(hour=hour, minute=minute)

        # no next-day rollover - only keep same-day times at/after threshold
        if dt < threshold:
            continue

        final.append(e)

    return {
        "status": "success",
        response_key: final
    }

def handle_connectional_matrix(request: ContingencyRequest):
    # Validate input
    if len(request.location) != 2:
        raise HTTPException(400, "Location must include two stations")
    sta, stb = request.location

    # Build query & FAISS lookup
    peak = classify_time_period(request.time).replace("_", " ")
    query = f"{sta} {stb} SECTION C CONNECTIONAL MATRIX {peak} Peak"
    raw = search_faiss_d2(query, top_k=50)

    # Fallback scan if no FAISS hits
    if not raw:
        raw = [
            entry for entry in meta_d2
            if re.search(r"SECTION\s+C:\s*CONNECTIONAL\s+MATRIX", entry["text"], re.IGNORECASE)
        ]

    # Setup regexes
    cm_re  = re.compile(r"CONNECTIONAL\s+MATRIX", re.IGNORECASE)
    split_re = re.compile(r"\s*\|\s*")

    entries = []
    split_re = re.compile(r"\s*\|\s*")
    cm_re = re.compile(r"CONNECTIONAL\s+MATRIX", re.IGNORECASE)

    # Regex to grab each "train line" or the final "Last Train" chunk
    row_pattern = re.compile(
        r"(?:^|\s*)" 
        r"(Last Train\b.*?$|"  
        r"\d{1,2}[:.]\d{2}\s+[^\d]+?(?=(?:\d{1,2}[:.]\d{2}|Last Train|$)))",
        re.MULTILINE
    )

    for r in raw:
        txt = r["text"]
        if not cm_re.search(txt):
            continue

        parts = split_re.split(txt)
        if len(parts) < 7:
            continue

        item = re.sub(r'(?i)^row:\s*', "", parts[2]).strip()
        if not (sta.lower() in item.lower() or stb.lower() in item.lower()):
            continue

        category = parts[3].strip()
        hold_mon_sat = parts[4].strip()
        hold_sun = parts[5].strip()
        notes_blob = parts[6].strip()

        lines = [f"{category} {hold_mon_sat} {hold_sun}"]

        # Split off "Last Train" if present
        last_train = ""
        m_last = re.search(r"(Last Train.*)$", notes_blob)
        if m_last:
            last_train = m_last.group(1).strip()
            notes_blob = notes_blob[:m_last.start()].strip()

        #  Grab every chunk that starts with a time "HH:MM" or "H.MM"
        #    and goes up until the next time or end.
        time_chunks = re.split(
            r"(?=\d{1,2}[.:]\d{2}\b)",
            notes_blob
        )
        for chunk in time_chunks:
            chunk = chunk.strip()
            if not chunk:
                continue
            # Ensure it really starts with a timestamp:
            if re.match(r"^\d{1,2}[.:]\d{2}\b", chunk):
                chunk = re.sub(r"(\d{1,2})\.(\d{2})", r"\1:\2", chunk)
                lines.append(chunk)

        # Finally append the Last Train line if any
        if last_train:
            lines.append(last_train)

        entries.append({
            "item": item,
            "rows": lines,
            "match_score": r.get("score")
        })
    return {
        "status": "success",
        "connectional_matrix": entries
    }






# Embedding helper
# def get_embedding(text: str) -> np.ndarray:
#     response = client.embeddings.create(model="text-embedding-3-small", input=[text])
#     emb = np.array(response.data[0].embedding, dtype=np.float32)
#     faiss.normalize_L2(emb.reshape(1, -1))
#     return emb.reshape(1, -1)


# FAISS search over D2

def search_faiss_d2(query_text: str, top_k: int = 5):
    query_vec = get_embedding(query_text)
    distances, indices = index_d2.search(query_vec, top_k)
    results = []
    for i, dist in zip(indices[0], distances[0]):
        results.append({
            "score": float(dist),
            "text": meta_d2[i]["text"],
            "source": meta_d2[i].get("source", "D2")
        })
    return results



def handle_general_semantic(request):
    if len(request.location) != 2:
        raise HTTPException(status_code=400, detail="Location must include two stations")

    query = f"{request.type} contingency {request.location[0]} or {request.location[1]} " #GE Main Line
    results = search_faiss_d2(query)

    if not results:
        return {"status": "not_found", "message": "No relevant stop orders found."}

    return {
        "status": "success",
        "query": query,
        "top_matches": results
    }

_period_map = {
    "AM_PEAK":  "MORNING DEPARTURES",
    "PM_PEAK":  "AFTERNOON DEPARTURES",
    "OFF_PEAK": "OTHER"
}

INDEX_PATH = "json/faiss_stabling.index"
META_PATH  = "json/faiss_stabling_metadata.json"
if not os.path.exists(INDEX_PATH) or not os.path.exists(META_PATH):
    raise FileNotFoundError("Stabling index or metadata not found")

stabling_index = faiss.read_index(INDEX_PATH)
with open(META_PATH, "r", encoding="utf-8") as f:
    meta_stabling = json.load(f)

def handle_stabling(request: ContingencyRequest):
    # Validate input
    if len(request.location) != 2:
        raise HTTPException(400, "Location must include two stations")
    sta, stb = [s.lower() for s in request.location]

    # Figure out which stabling‐period we want
    # AM_PEAK / PM_PEAK / OFF_PEAK
    peak_tag       = classify_time_period(request.time)
    desired_period = {
        "AM_PEAK":  "MORNING DEPARTURES",
        "PM_PEAK":  "AFTERNOON DEPARTURES",
        "OFF_PEAK": "OTHER"
    }[peak_tag]
    # Always accept the special "MORNING/AFTERNOON ARRIVALS" as well
    acceptable_periods = {desired_period, "MORNING/AFTERNOON ARRIVALS"}

    # Semantic FAISS lookup
    query = f"{sta} {stb} SECTION E TRAIN STABLING {desired_period}"
    qvec  = get_embedding(query)
    D, I  = stabling_index.search(qvec, 20)
    hits  = [
        {"meta": meta_stabling[idx], "score": float(D[0][i])}
        for i, idx in enumerate(I[0])
    ]

    # Keep only those in one of our acceptable periods
    hits = [h for h in hits if h["meta"]["period"] in acceptable_periods]

    # If that yields nothing mentioning our station, fallback to scanning ALL meta
    def mentions_station(plan):
        text = plan["plan_name"].lower()
        if sta in text or stb in text:
            return True
        for e in plan["entries"]:
            combined = " ".join([
                e.get("departure_time",""),
                e.get("origin_destination",""),
                e.get("stock",""),
                e.get("notes","")
            ]).lower()
            if sta in combined or stb in combined:
                return True
        return False

    if not any(mentions_station(h["meta"]) for h in hits):
        hits = [
            {"meta": m, "score": None}
            for m in meta_stabling
            if m["period"] in acceptable_periods and mentions_station(m)
        ]

    # Collect all matching entries
    result_entries = []
    for hit in hits:
        plan = hit["meta"]
        if plan["period"] not in acceptable_periods:
            continue
        for e in plan["entries"]:
            result_entries.append({
                "train_code":         e.get("train_code"),
                "departure_time":     e.get("departure_time"),
                "origin_destination": e.get("origin_destination"),
                "stock":              e.get("stock"),
                "notes":              e.get("notes"),
                "match_score":        hit["score"]
            })

    return {
        "status":  "success",
        "periods_considered": list(acceptable_periods),
        "stabling": result_entries
    }




# ----------- Main Route -----------
@app.post("/get-contingency-plan")
def get_contingency_plan(request: ContingencyRequest):
    dispatch_table = {
        "running_as_booked": handle_running_as_booked,
        "amended_services": handle_amended_services,
        "stop_orders": handle_stop_orders,
        "unit_shortages": handle_unit_shortages,
        "special_table": handle_special_table,
        "connectional_matrix":    handle_connectional_matrix,
        "stabling":             handle_stabling,
        "general_handler": handle_general_semantic
    }

    service_text = request.service_type.lower()

    # Regex-based keyword inference
    if "running_as_booked" in service_text or re.search(r"\brunning\b|\bbooked\b", service_text):
        handler_key = "running_as_booked"
    elif "amended_services" in service_text or re.search(r"\bamended\b|\bdiverted\b|\bmodified\b|\bcancelled\b|\bcancel\b|\bcancellation\b", service_text):
        handler_key = "amended_services"
    elif "stop_orders" in service_text \
            or re.search(r"\bstop\b|\bstoppers\b|\bstop\s+orders\b", service_text):
        handler_key = "stop_orders"
    elif "unit_shortages" in service_text \
            or re.search(
        r"\bunit shortage[s]?\b"
        r"|\binstructions for unit shortages\b"
        r"|\bdepot\b",
        service_text
    ):
        handler_key = "unit_shortages"
    elif re.search(r"\b(?:golden|special|service[s]?|stop\s+orders?)\b", service_text) \
         or re.search(r"\b(?:heavy\s+loading[s]?|known\s+heavy\s+loadings)\b", service_text):
        handler_key = "special_table"
    elif re.search(r"\b(?:connectional_matrix|connection|connectional|matrix)\b", service_text):
        handler_key = "connectional_matrix"
    elif re.search(r"\bstabling\b|\btrain\s+stabling\b", service_text):
        handler_key = "stabling"
    else:
        handler_key = "general_handler"

    return dispatch_table[handler_key](request)





# from typing import Dict
#
# from fastapi import FastAPI, HTTPException, Query, Depends
# from sqlalchemy.orm import Session
# from fastapi.middleware.cors import CORSMiddleware
# from pydantic import BaseModel
# import pandas as pd
# import joblib
# import re
# import logging
# import requests
# import numpy as np
# import faiss
# import json
# from typing import List
# from datetime import datetime, timedelta
# from requests.auth import HTTPBasicAuth
# from difflib import get_close_matches
# from openai import OpenAI
# import os
# from dotenv import load_dotenv
# from app.db import User, UserCreate, UserLogin, get_db, hash_password, verify_password
#
#
# # Load environment variables
# load_dotenv()
# RTT_USERNAME = os.getenv("RTT_USERNAME")
# RTT_API_KEY = os.getenv("RTT_API_KEY")
# OPEN_API_KEY = os.getenv("OPEN_API_KEY")
# client = OpenAI(api_key=OPEN_API_KEY)
#
# # Configure logging
# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)
#
# # Load CatBoost model
# cat_model = joblib.load("catboost_model.pkl")
#
# # Initialize FastAPI
# app = FastAPI(title="Train Delay Predictor - CatBoost with Live Data")
#
# app.add_middleware(CORSMiddleware,
#     allow_origins=["http://localhost:5173"],
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],)
#
# # Request schema for prediction
# class DelayRequest(BaseModel):
#     current_station_code: str
#     target_station_code: str
#     day_of_week: int
#     is_weekend: int
#     actual_travel_time_to_next: float
#     hour_of_day: int
#     is_peak_hour: int
#     is_holiday: int
#     is_first_station: int
#     is_last_station: int
#     previous_arrival_delay: float
#     cumulative_delay: float
#     prev_delay_1: float
#     prev_delay_2: float
#
#
# # Response schema for prediction
# class JourneyDelayResponse(BaseModel):
#     segment_delays: Dict[str, float]
#     summary: str
#
# station_sequence = ["NRW", "DIS", "SMK", "IPS", "MNG", "COL", "SRA", "CHE", "LST"]
# station_index_map = {code: idx for idx, code in enumerate(station_sequence)}
#
# @app.post("/register")
# def register_user(user: UserCreate, db: Session = Depends(get_db)):
#     existing_user = db.query(User).filter(User.username == user.username).first()
#     if existing_user:
#         raise HTTPException(status_code=400, detail="Username already registered")
#
#     hashed_password = hash_password(user.password)
#     db_user = User(username=user.username, password=hashed_password, role=user.role)
#     db.add(db_user)
#     db.commit()
#     db.refresh(db_user)
#     return {"status": True, "message": f"User '{user.username}' registered successfully"}
#
# @app.post("/login")
# def login_user(user: UserLogin, db: Session = Depends(get_db)):
#     db_user = db.query(User).filter(User.username == user.username).first()
#     if not db_user or not verify_password(user.password, db_user.password):
#         raise HTTPException(status_code=401, detail="Invalid username or password")
#     return {"status": True, "message": f"User '{db_user.username}' logged in successfully", "role": db_user.role}
#
# # Prediction endpoint
# @app.post("/journey-predict", response_model=JourneyDelayResponse)
# def predict_journey_delay(request: DelayRequest):
#     try:
#         if not request.current_station_code or not request.target_station_code:
#             raise HTTPException(status_code=400, detail="Both current_station_code and target_station_code are required")
#
#         try:
#             start_index = station_sequence.index(request.current_station_code)
#             end_index = station_sequence.index(request.target_station_code)
#         except ValueError:
#             raise HTTPException(status_code=400, detail="Invalid station codes in route")
#
#             # determine forward or backward routing
#         if start_index < end_index:
#             path = station_sequence[start_index: end_index + 1]
#         else:
#             # reverse the slice if they asked backwards
#             path = station_sequence[end_index: start_index + 1][::-1]
#
#
#         delays = {}
#         current_delay = request.previous_arrival_delay
#
#         for i in range(len(path) - 1):
#             curr_station = path[i]
#             next_station = path[i + 1]
#             try:
#                 station_index = float(station_index_map[curr_station])
#                 station_day_interaction = station_index * request.day_of_week
#             except KeyError:
#                 raise HTTPException(status_code=400, detail=f"Station code {curr_station} not found in station_index_map.")
#
#             input_data = pd.DataFrame([{
#                 'day_of_week': request.day_of_week,
#                 'is_weekend': request.is_weekend,
#                 'actual_travel_time_to_next': request.actual_travel_time_to_next,
#                 'hour_of_day': request.hour_of_day,
#                 'is_peak_hour': request.is_peak_hour,
#                 'is_holiday': request.is_holiday,
#                 'station_index': station_index,
#                 'is_first_station': 1 if i == 0 else 0,
#                 'is_last_station': 1 if i == len(path) - 2 else 0,
#                 'previous_arrival_delay': current_delay,
#                 'cumulative_delay': current_delay,
#                 'prev_delay_1': current_delay,
#                 'prev_delay_2': 0.0,
#                 'station_day_interaction': station_day_interaction
#             }])
#
#             predicted_delay = cat_model.predict(input_data)[0]
#             segment_key = f"{curr_station}->{next_station}"
#             delays[segment_key] = float(predicted_delay)
#
#             # Propagate
#             current_delay = predicted_delay
#
#         summary_message = f"Predicted total arrival delay from {request.current_station_code} to {request.target_station_code} is {round(current_delay, 2)} minutes."
#
#         return JourneyDelayResponse(
#             segment_delays=delays,
#             summary=summary_message
#         )
#
#     except Exception as e:
#         logger.error(str(e))
#         raise HTTPException(status_code=500, detail=str(e))
#
#
# # Live train services lookup
# @app.get("/live-services/")
# def get_live_services(station_code: str = Query(..., description="CRS station code like 'NRW' for Norwich")):
#     try:
#         url = f"https://api.rtt.io/api/v1/json/search/{station_code}"
#         response = requests.get(url, auth=HTTPBasicAuth(RTT_USERNAME, RTT_API_KEY), verify=False)
#         if response.status_code == 200:
#             return response.json()
#         else:
#             raise HTTPException(status_code=response.status_code, detail=response.text)
#     except Exception as e:
#         logger.error(str(e))
#         raise HTTPException(status_code=500, detail=str(e))
#
# ## -----------TRAIN CONTIGENCY----------
# # ----------- Input Model -----------
# class ContingencyRequest(BaseModel):
#     location: List[str]
#     type: str
#     time: str
#     expected_delay_minutes: int
#     service_type: str
#
#
# # Load FAISS index and metadata for D3 contingency
# with open("json/faiss_d3_metadata.json") as f:
#     meta_d3 = json.load(f)
# d3_embeddings = np.load("json/faiss_d3_embeddings.npy")
# faiss.normalize_L2(d3_embeddings)
# index_d3 = faiss.IndexFlatIP(d3_embeddings.shape[1])
# index_d3.add(d3_embeddings)
#
# with open("json/faiss_d2_metadata.json") as f:
#     meta_d2 = json.load(f)
# d2_embeddings = np.load("json/faiss_d2_embeddings.npy")
# faiss.normalize_L2(d2_embeddings)
# index_d2 = faiss.IndexFlatIP(d2_embeddings.shape[1])
# index_d2.add(d2_embeddings)
#
# # Load live station and contingency data
# with open("output/structured_d3_contingencies.json") as f:
#     contingency_data = json.load(f)
#
# with open("json/livst-nrch-list.json") as f:
#     livst_nrch_data = json.load(f)
#
# with open("json/filtered_stations.json") as f:
#     station_info = json.load(f)
#
# # Embedding helper
# def get_embedding(text: str) -> np.ndarray:
#     response = client.embeddings.create(model="text-embedding-3-small", input=[text])
#     emb = np.array(response.data[0].embedding, dtype=np.float32)
#     faiss.normalize_L2(emb.reshape(1, -1))
#     return emb.reshape(1, -1)
#
# # FAISS search
# def search_faiss_d3(query_text: str, top_k: int = 5):
#     query_vec = get_embedding(query_text)
#     distances, indices = index_d3.search(query_vec, top_k)
#     results = []
#     for i, dist in zip(indices[0], distances[0]):
#         results.append({"text": meta_d3[i]["text"], "score": float(dist)})
#     return results
#
# # Parsing metadata text
# def parse_metadata_text(text: str) -> dict:
#     parsed = {}
#     for line in text.splitlines():
#         if ':' in line:
#             key, val = line.split(':', 1)
#             parsed[key.strip().lower()] = val.strip()
#     return parsed
#
# def parse_schedule_time(t: str) -> datetime:
#     if not t:
#         return None
#     has_half = t.endswith("H")
#     t = t.rstrip("H")
#     try:
#         dt = datetime.strptime(t, "%H%M")
#         if has_half:
#             dt += timedelta(seconds=30)
#         return dt
#     except ValueError:
#         return None
#
# def classify_time_period(time_str: str):
#     t = datetime.strptime(time_str, "%H:%M").time()
#     if t >= datetime.strptime("06:00", "%H:%M").time() and t <= datetime.strptime("09:59", "%H:%M").time():
#         return "AM_PEAK"
#     elif t >= datetime.strptime("16:00", "%H:%M").time() and t <= datetime.strptime("19:00", "%H:%M").time():
#         return "PM_PEAK"
#     else:
#         return "OFF_PEAK"
#
# def extract_stations_from_sections(sections: List[str]) -> List[str]:
#     """Extract and normalize station names from section strings."""
#     seen = set()
#     for section in sections:
#         parts = re.split(r"[&/;\-]", section.lower())
#         for part in parts:
#             name = part.strip()
#             if name:
#                 seen.add(name)
#     return list(seen)
#
# def station_match(station: str, available_stations: List[str]) -> bool:
#     matches = get_close_matches(station.lower(), available_stations, n=1, cutoff=0.6)
#     if not matches:
#         print(f"[DEBUG] No match for '{station}' in {available_stations}")
#     return bool(matches)
#
# def get_acronym(station_name):
#     for s in station_info:
#         if station_name.lower() in [s["name"].lower(), s.get("alpha3", "").lower()]:
#             return s.get("acronym")
#     return None
#
# def fill_customer_message_placeholders(
#     cm: dict,
#     request: ContingencyRequest
# ) -> dict:
#     import re
#     from datetime import datetime, timedelta
#
#     now_str   = datetime.now().strftime("%H:%M")
#     reopen_dt = (datetime.now() + timedelta(minutes=request.expected_delay_minutes)).strftime("%H:%M")
#
#     out = cm.copy()
#     # timestamp
#     out["timestamp"] = now_str
#
#     # status_summary - first xxx -> type, reopen at xxx -> reopen_dt
#     status = out.get("status_summary", "")
#     status = re.sub(r"\bxxx\b", request.type, status, count=1, flags=re.IGNORECASE)
#     status = re.sub(r"(reopen at )xxx", fr"\1{reopen_dt}", status, flags=re.IGNORECASE)
#     out["status_summary"] = status
#
#     # service_note - replace xx:xx with reopen_dt
#     note = out.get("service_note", "")
#     out["service_note"] = note.replace("xx:xx", reopen_dt)
#
#     return out
#
# def map_period_tag_to_plan(period_tag: str) -> str:
#     # period_tag is one of AM_PEAK / PM_PEAK / OFF_PEAK
#     return {
#         "AM_PEAK":   "MORNING DEPARTURES",
#         "PM_PEAK":   "AFTERNOON DEPARTURES",
#         "OFF_PEAK":  "OTHER"
#     }[period_tag]
#
# # Main handler
#
# def handle_running_as_booked(request):
#     if len(request.location) != 2:
#         raise HTTPException(status_code=400, detail="Location must include two stations")
#
#     sta, stb = request.location
#     # if the second station is Norwich, use Trowse in the FAISS query instead
#     query_stb = "Trowse" if stb.strip().lower() == "norwich" else stb
#
#     query = f"{request.type} blockage between {sta} and {query_stb}"
#     results = search_faiss_d3(query)
#
#     match_locations = [sta.lower(), query_stb.lower()]
#     matched_plan = None
#     for result in results:
#         parsed = parse_metadata_text(result["text"])
#         raw_section = parsed.get("affected_section", "")
#         extracted_stations = [x.strip().lower() for x in re.split(r"[;/&]", raw_section)]
#         extracted_stations = list(set(filter(None, extracted_stations)))
#
#         if parsed.get("type", "").lower() == request.type.lower() and all(
#                 station_match(station, extracted_stations) for station in match_locations):
#             matched_plan = parsed
#             break
#
#     if not matched_plan:
#         raise HTTPException(status_code=404, detail="No matching contingency found for given location and type.")
#
#     acronym = next((s["acronym"] for s in station_info if s["name"].lower() == request.location[0].lower()), None)
#     if not acronym:
#         raise HTTPException(status_code=404, detail=f"Station acronym not found for {request.location[0]}")
#
#     request_time = datetime.strptime(request.time, "%H:%M")
#     delay_cutoff = request_time + timedelta(minutes=request.expected_delay_minutes)
#     cutoff_time = datetime.strptime("01:33", "%H:%M")
#     if cutoff_time <= delay_cutoff:
#         cutoff_time += timedelta(days=1)
#
#     trains_by_peak = {"AM_PEAK": [], "PM_PEAK": [], "OFF_PEAK": []}
#     for train in livst_nrch_data:
#         train_uid = train["JsonScheduleV1"]["CIF_train_uid"]
#         signalling_id = train["JsonScheduleV1"]["schedule_segment"].get("signalling_id")
#         locations = train["JsonScheduleV1"]["schedule_segment"].get("schedule_location", [])
#
#         for loc in locations:
#             if loc.get("tiploc_code") == acronym:
#                 arr_time_raw = loc.get("arrival") or loc.get("pass") or loc.get("departure")
#                 arr_time = parse_schedule_time(arr_time_raw)
#                 if not arr_time:
#                     continue
#                 if arr_time < delay_cutoff:
#                     arr_time += timedelta(days=1)
#                 if delay_cutoff <= arr_time <= cutoff_time:
#                     classified_peak = classify_time_period(arr_time.strftime("%H:%M"))
#                     trains_by_peak[classified_peak].append({
#                         "train_uid": train_uid,
#                         "signalling_id": signalling_id,
#                         "arrival_time": arr_time.strftime("%H:%M"),
#                         "at": acronym
#                     })
#                     break
#
#     updated_schedule = {"AM_PEAK": None, "PM_PEAK": None, "OFF_PEAK": None}
#     for period in ["AM_PEAK", "PM_PEAK", "OFF_PEAK"]:
#         delay_string = "All: Greater Anglia services that are unaffected by this incident"
#         delay_hours = 0
#
#         peak_block = matched_plan.get("service_schedule > running_as_booked", {})
#         if isinstance(peak_block, dict):
#             ga_services = peak_block.get(period, {})
#             if isinstance(ga_services, str):
#                 delay_string = ga_services
#             elif isinstance(ga_services, dict):
#                 delay_string = ga_services.get("note", delay_string)
#
#         match = re.match(r"^\s*(\d+)\s+per\s+hour", delay_string.strip().lower())
#         if match:
#             delay_hours = int(match.group(1))
#
#         adjusted_trains = []
#         for t in trains_by_peak[period]:
#             original_time = datetime.strptime(t["arrival_time"], "%H:%M")
#             updated_time = original_time + timedelta(hours=delay_hours)
#             adjusted_trains.append({
#                 "train_uid": t["train_uid"],
#                 "signalling_id": t["signalling_id"],
#                 "original_arrival_time": t["arrival_time"],
#                 "updated_arrival_time": updated_time.strftime("%H:%M"),
#                 "at": t["at"]
#             })
#
#         updated_schedule[period] = {
#             "Greater Anglia G/E Services": {
#                 "note": delay_string,
#                 "train_uids": adjusted_trains
#             }
#         }
#
#     raw_cm = matched_plan.get("electronic_information > greater_anglia", None)
#     if raw_cm is None:
#         raise HTTPException(500, "No customer_message found")
#
#     # If it’s a string, parse it
#     if isinstance(raw_cm, str):
#         try:
#             cust = json.loads(raw_cm)
#         except json.JSONDecodeError:
#             raise HTTPException(500, "Unable to parse customer_message JSON")
#     elif isinstance(raw_cm, dict):
#         cust = raw_cm
#     else:
#         raise HTTPException(500, "Invalid customer_message format")
#
#     # Fill in the placeholders
#     cust_filled = fill_customer_message_placeholders(cust, request)
#
#     return {
#         "status": "success",
#         "contingency_code": matched_plan.get("contingency_code"),
#         "title": matched_plan.get("title"),
#         "affected_section": matched_plan.get("affected_section"),
#         "expected_delay": f"Up to {request.expected_delay_minutes} minutes",
#         "running_as_booked": updated_schedule,
#         "amended_services": matched_plan.get("amended_services"),
#         "alternative_transport": matched_plan.get("alternative_transport", []),
#         "customer_message": cust_filled
#     }
#
#
# def handle_amended_services(request):
#
#     # Validate input
#     if len(request.location) != 2:
#         raise HTTPException(400, "Location must include two stations")
#
#
#     sta, stb = request.location
#     # if the second station is Norwich, use Trowse in the FAISS query instead
#     query_stb = "Trowse" if stb.strip().lower() == "norwich" else stb
#     # Semantic FAISS search for the right plan
#     query = f"{request.type} blockage between {sta} and {query_stb}"
#     print(query)
#     results = search_faiss_d3(query)
#
#     match_locations = [sta.lower(), query_stb.lower()]
#     matched_plan = None
#     for r in results:
#         meta = parse_metadata_text(r["text"])
#         stations = {
#             s.strip().lower()
#             for s in re.split(r"[;/&]", meta.get("affected_section",""))
#             if s.strip()
#         }
#         if (meta.get("type","").lower() == request.type.lower()
#             and all(loc.lower() in stations for loc in match_locations)):
#             matched_plan = meta
#             break
#     if not matched_plan:
#         raise HTTPException(404, "No matching contingency found.")
#
#     # Resolve station acronym
#     acronym = next(
#         (s["acronym"] for s in station_info
#          if request.location[0].lower() in {s["name"].lower(), s.get("alpha3","").lower()}),
#         None
#     )
#     if not acronym:
#         raise HTTPException(404, f"Acronym not found for {request.location[0]}")
#
#     # Parse request times
#     req_time   = datetime.strptime(request.time, "%H:%M")
#     window_end = req_time + timedelta(minutes=request.expected_delay_minutes)
#
#     # Load and parse amended_services JSON
#     try:
#         block = json.loads(matched_plan.get("service_schedule > amended_services","{}"))
#     except:
#         block = {}
#     delay_hours = 0
#     for peak_block in block.values():
#         for v in peak_block.values():
#             if isinstance(v, list) and v and "per hour" in v[0].lower():
#                 m = re.match(r"(\d+)\s+per\s+hour", v[0].lower())
#                 if m:
#                     delay_hours = int(m.group(1))
#                 break
#         if delay_hours:
#             break
#
#     # Gather all trains at/after req_time
#     station_trains = []
#     for tr in livst_nrch_data:
#         uid = tr["JsonScheduleV1"].get("CIF_train_uid")
#         seg = tr["JsonScheduleV1"].get("schedule_segment", {})
#         head = seg.get("CIF_headcode") or uid
#         sig = seg.get("signalling_id")
#         for loc in seg.get("schedule_location", []):
#             if loc.get("tiploc_code") != acronym:
#                 continue
#             atime = parse_schedule_time(
#                 loc.get("arrival") or loc.get("pass") or loc.get("departure")
#             )
#             if not atime or atime < req_time:
#                 continue
#             station_trains.append({
#                 "uid": uid,
#                 "headcode": head,
#                 "sig": sig,
#                 "time": atime
#             })
#             break
#     station_trains.sort(key=lambda x: x["time"])
#
#     # Split into in-window vs post-window
#     in_window   = [t for t in station_trains if t["time"] < window_end]
#     post_window = [t for t in station_trains if t["time"] >= window_end]
#
#     # Single-pass skip/pick over in_window
#     picked    = []
#     cancelled = []
#     next_allowed = req_time
#     for t in in_window:
#         if t["time"] >= next_allowed:
#             picked.append(t)
#             next_allowed = t["time"] + timedelta(hours=delay_hours)
#         else:
#             cancelled.append(t)
#
#     # Dedupe cancelled by UID
#     unique_cancelled = []
#     seen_c = set()
#     for t in cancelled:
#         if t["uid"] not in seen_c:
#             unique_cancelled.append(t)
#             seen_c.add(t["uid"])
#
#     # Combine picked + post_window, then dedupe final
#     final = []
#     seen_f = set()
#     for t in picked + post_window:
#         if t["uid"] not in seen_f:
#             final.append(t)
#             seen_f.add(t["uid"])
#
#     # Group final trains by peak
#     result = {"AM_PEAK": [], "PM_PEAK": [], "OFF_PEAK": []}
#     for t in final:
#         peak = classify_time_period(t["time"].strftime("%H:%M"))
#         result[peak].append({
#             "train_uid": t["uid"],
#             "cif_headcode": t.get("headcode"),
#             "signalling_id": t["sig"],
#             "arrival_time": t["time"].strftime("%H:%M"),
#             "at": acronym
#         })
#
#         # Extract “Special Stop Orders” cancellations from D2
#         # Build a semantic query for the Special Stop Orders section
#     stop_query = f"GE Main line Services ({classify_time_period(request.time).replace('_', ' ')}) Special Stop Orders"
#
#     raw_results = search_faiss_d2(stop_query, top_k=70)
#
#     # Build a case‐insensitive regex for the current peak period
#     peak = classify_time_period(request.time).replace("_", " ")
#     pattern = re.compile(rf"\b{re.escape(peak)}\b", re.IGNORECASE)
#
#     # Filter + extract segments from each matching entry
#     d2_results = []
#     for r in raw_results:
#         if not pattern.search(r["text"]):
#             continue
#
#         parts = [p.strip() for p in r["text"].split("|")]
#         if len(parts) < 4:
#             continue
#
#         # Clean up segment_1 and segment_2
#         segment_1 = re.sub(r'(?i)^row:\s*', "", parts[2])
#         segment_2 = f"Call additionally at {parts[3]}"
#
#         # Skip any entries where segment_1 has no digit
#         if not re.search(r"\d", segment_1):
#             continue
#
#         # Append only the two segments
#         d2_results.append({
#             "segment_1": segment_1,
#             "segment_2": segment_2
#         })
#
#     # Return structured JSON
#     return {
#         "status": "success",
#         "contingency_code": matched_plan.get("contingency_code"),
#         "title": matched_plan.get("title"),
#         "affected_section": matched_plan.get("affected_section"),
#         "cancelled_trains": [
#             {
#                 "train_uid": t["uid"],
#                 "cif_headcode": t.get("headcode"),
#                 "arrival_time": t["time"].strftime("%H:%M")
#             }
#             for t in unique_cancelled
#         ],
#         "amended_services": result,
#         "stop_order_cancellations": d2_results
#     }
#
# def handle_stop_orders(request):
#     # Validate input
#     if len(request.location) != 2:
#         raise HTTPException(400, "Location must include two stations")
#
#     # Build semantic query for D2
#     peak = classify_time_period(request.time).replace("_", " ")
#     stop_query = (
#         f"GE Main line Services ({peak}) Special Stop Orders "
#         f"{request.location[0]} {request.location[1]}"
#     )
#     raw_results = search_faiss_d2(stop_query, top_k=70)
#
#     # Case‐insensitive peak filter
#     pattern = re.compile(rf"\b{re.escape(peak)}\b", re.IGNORECASE)
#
#     d2_results = []
#     for r in raw_results:
#         text = r["text"]
#         if not pattern.search(text):
#             continue
#
#         parts = [p.strip() for p in text.split("|")]
#         pipe_count = text.count("|")
#
#         # If exactly 6 pipes, use 4 & 5 for seg1, 6 & 7 for seg2
#         if pipe_count == 6 and len(parts) >= 7:
#             segment_1 = ", ".join(parts[3:5])
#             segment_2 = ", ".join(parts[5:7])
#
#         # Otherwise fallback to Row vs Call logic
#         elif len(parts) >= 4:
#             segment_1 = re.sub(r'(?i)^row:\s*', "", parts[2])
#             segment_2 = f"Call additionally at {parts[3]}"
#
#         else:
#             continue
#
#         # Skip if no digit in segment_1
#         if not re.search(r"\d", segment_1):
#             continue
#
#         d2_results.append({
#             "segment_1": segment_1,
#             "segment_2": segment_2
#         })
#
#     # Return only the cleaned segments
#     return {
#         "status": "success",
#         "stop_orders": d2_results
#     }
#
#
#
# def handle_unit_shortages(request):
#     # Validate input
#     if len(request.location) != 2:
#         raise HTTPException(400, "Location must include two stations")
#
#     # Initial D2 query for Unit Shortages (Colchester CS)
#     peak = classify_time_period(request.time).replace("_", " ")
#     base_query = (
#         f"Instructions for Unit Shortages | "
#         f"{request.location[0]} {request.location[1]} | {peak} Peak"
#     )
#     raw = search_faiss_d2(base_query, top_k=50)
#
#     table_re = re.compile(r"Instructions for Unit Shortages", re.IGNORECASE)
#     entries = []
#     for r in raw:
#         txt = r["text"]
#         if not table_re.search(txt):
#             continue
#         parts = [p.strip() for p in txt.split("|")]
#         if len(parts) < 5:
#             continue
#
#         loc     = re.sub(r'(?i)^row:\s*', "", parts[2])
#         qty     = parts[3]
#         call    = parts[4]
#         note    = parts[5] if len(parts) > 5 else ""
#         if not re.search(r"\d", qty):
#             continue
#
#         entries.append({
#             "location": loc,
#             "unit_quantity": qty,
#             "service_call": call,
#             "note": note
#         })
#
#     # Keep only Colchester CS
#     entries = [e for e in entries if e["location"].lower() == "colchester cs"]
#
#     # Now pull in the “stepping up LHCS sets at Norwich” rows
#     extra_query = "Instructions for stepping up LHCS sets at Norwich"
#     extra_raw   = search_faiss_d2(extra_query, top_k=10)
#
#     # Regex to confirm we’re in the correct table
#     step_re = re.compile(r"stepping up LHCS sets at Norwich", re.IGNORECASE)
#
#     # We expect two rows - parse both
#     for r in extra_raw:
#         txt = r["text"]
#         if not step_re.search(txt):
#             continue
#         parts = [p.strip() for p in txt.split("|")]
#         # must have at least 4 segments ..., Row:X, Y
#         if len(parts) < 4:
#             continue
#
#         # strip “Row:” and join the two segments
#         seg1 = re.sub(r'(?i)^row:\s*', "", parts[2])
#         seg2 = parts[3]
#         combined = f"{seg1}, {seg2}".strip()
#
#         entries.append({
#             "location": "Norwich",
#             "unit_quantity": None,
#             "service_call": combined,
#             "note": ""
#         })
#
#
#
#     return {
#         "status": "success",
#         "unit_shortages": entries
#     }
#
#     # Filter to only Colchester CS
#     entries = [e for e in entries if e["location"].lower() == "colchester cs"]
#
#     # Perform two extra searches and append their parsed entries
#     for extra in ("Norwich Crown Point LHCS", "Norwich Crown Point DMU fleet"):
#         extra_query = f"Instructions for Unit Shortages | {extra}"
#         extra_raw = search_faiss_d2(extra_query, top_k=1)
#         for r in extra_raw:
#             txt = r["text"]
#             if not table_re.search(txt):
#                 continue
#             parts = [p.strip() for p in txt.split("|")]
#             if len(parts) < 5:
#                 continue
#
#             loc2     = re.sub(r'(?i)^row:\s*', "", parts[2])
#             qty2     = parts[3]
#             call2    = parts[4]
#             note2    = parts[5] if len(parts) > 5 else ""
#             if not re.search(r"\d", qty2):
#                 continue
#
#             entries.append({
#                 "location": loc2,
#                 "unit_quantity": qty2,
#                 "service_call": call2,
#                 "note": note2
#             })
#
#     return {
#         "status": "success",
#         "unit_shortages": entries
#     }
#
# def handle_special_table(request: ContingencyRequest):
#     # Validate input
#     if len(request.location) != 2:
#         raise HTTPException(400, "Location must include two stations")
#
#     loc0, loc1 = request.location
#     peak = classify_time_period(request.time).replace("_", " ")
#
#     # Compute threshold: request.time + expected_delay_minutes
#     req_dt    = datetime.strptime(request.time, "%H:%M")
#     threshold = req_dt + timedelta(minutes=request.expected_delay_minutes)
#
#     # Decide which table & response key
#     st = request.service_type.lower()
#     if "golden" in st:
#         table_name, response_key = "Golden Services", "golden_services"
#     elif "heavy loading" in st:
#         table_name, response_key = "Known Heavy Loadings", "known_heavy_loadings"
#     else:
#         raise HTTPException(400, f"Unsupported special table: {request.service_type}")
#
#     # Semantic query
#     query = f"Table: {table_name} | {loc0} {loc1} | {peak} Peak"
#     raw_results = search_faiss_d2(query, top_k=50)
#
#     # Filter & parse into entries
#     table_re = re.compile(re.escape(table_name), re.IGNORECASE)
#     time_re  = re.compile(r"\b(\d{1,2}[.:]\d{2})\b")
#     entries = []
#
#     for r in raw_results:
#         txt = r["text"]
#         if not table_re.search(txt):
#             continue
#         if re.search(r"\bCambridge\b", txt, re.IGNORECASE):
#             continue
#
#         parts = [p.strip() for p in txt.split("|")]
#         if len(parts) < 4:
#             continue
#
#         main   = re.sub(r'(?i)^row:\s*', "", parts[2])
#         detail = parts[3]
#
#         if not re.search(r"\d", main) \
#            or re.search(r"\bCambridge\b", main, re.IGNORECASE) \
#            or re.search(r"\bCambridge\b", detail, re.IGNORECASE):
#             continue
#
#         entries.append({
#             "item":        main,
#             "detail":      detail,
#             "raw_text":    txt,
#             "match_score": r.get("score"),
#             "source_id":   r.get("source")
#         })
#
#     # Second pass - filter by detail-time >= threshold
#     final = []
#     for e in entries:
#         m = time_re.search(e["detail"])
#         if not m:
#             continue
#         hh_mm = m.group(1).replace(".", ":")
#         hour, minute = map(int, hh_mm.split(":"))
#         # build dt on same date as req_dt
#         dt = req_dt.replace(hour=hour, minute=minute)
#
#         # no next-day rollover - only keep same-day times at/after threshold
#         if dt < threshold:
#             continue
#
#         final.append(e)
#
#     return {
#         "status": "success",
#         response_key: final
#     }
#
# def handle_connectional_matrix(request: ContingencyRequest):
#     # Validate input
#     if len(request.location) != 2:
#         raise HTTPException(400, "Location must include two stations")
#     sta, stb = request.location
#
#     # Build query & FAISS lookup
#     peak = classify_time_period(request.time).replace("_", " ")
#     query = f"{sta} {stb} SECTION C CONNECTIONAL MATRIX {peak} Peak"
#     raw = search_faiss_d2(query, top_k=20)
#
#     # Fallback scan if no FAISS hits
#     if not raw:
#         raw = [
#             entry for entry in meta_d2
#             if re.search(r"SECTION\s+C:\s*CONNECTIONAL\s+MATRIX", entry["text"], re.IGNORECASE)
#         ]
#
#     # Setup regexes
#     cm_re  = re.compile(r"CONNECTIONAL\s+MATRIX", re.IGNORECASE)
#     split_re = re.compile(r"\s*\|\s*")   # any amount of whitespace around '|'
#
#     entries = []
#     for r in raw:
#         txt = r["text"]
#         if not cm_re.search(txt):
#             continue
#
#         # Robust split on pipes (ignoring surrounding spaces)
#         parts = split_re.split(txt)
#
#         # need at least Section, Table, Row, and >= 1 detail column
#         if len(parts) < 4:
#             continue
#
#         # Extract the Row and everything else
#         item   = re.sub(r'(?i)^row:\s*', "", parts[2]).strip()
#         detail = " | ".join(p.strip() for p in parts[3:])
#
#         # Require at least one station name
#         if not (sta.lower() in item.lower() or stb.lower() in item.lower()):
#             continue
#
#         entries.append({
#             "item":       item,
#             "detail":     detail,
#             "match_score": r.get("score"),
#         })
#
#     return {
#         "status": "success",
#         "connectional_matrix": entries
#     }
#
#
#
#
#
# # Embedding helper
# # def get_embedding(text: str) -> np.ndarray:
# #     response = client.embeddings.create(model="text-embedding-3-small", input=[text])
# #     emb = np.array(response.data[0].embedding, dtype=np.float32)
# #     faiss.normalize_L2(emb.reshape(1, -1))
# #     return emb.reshape(1, -1)
#
#
# # FAISS search over D2
#
# def search_faiss_d2(query_text: str, top_k: int = 5):
#     query_vec = get_embedding(query_text)
#     distances, indices = index_d2.search(query_vec, top_k)
#     results = []
#     for i, dist in zip(indices[0], distances[0]):
#         results.append({
#             "score": float(dist),
#             "text": meta_d2[i]["text"],
#             "source": meta_d2[i].get("source", "D2")
#         })
#     return results
#
#
#
# def handle_general_semantic(request):
#     if len(request.location) != 2:
#         raise HTTPException(status_code=400, detail="Location must include two stations")
#
#     query = f"{request.type} contingency {request.location[0]} or {request.location[1]} " #GE Main Line
#     results = search_faiss_d2(query)
#
#     if not results:
#         return {"status": "not_found", "message": "No relevant stop orders found."}
#
#     return {
#         "status": "success",
#         "query": query,
#         "top_matches": results
#     }
#
# _period_map = {
#     "AM_PEAK":  "MORNING DEPARTURES",
#     "PM_PEAK":  "AFTERNOON DEPARTURES",
#     "OFF_PEAK": "OTHER"
# }
#
# INDEX_PATH = "json/faiss_stabling.index"
# META_PATH  = "json/faiss_stabling_metadata.json"
# if not os.path.exists(INDEX_PATH) or not os.path.exists(META_PATH):
#     raise FileNotFoundError("Stabling index or metadata not found")
#
# stabling_index = faiss.read_index(INDEX_PATH)
# with open(META_PATH, "r", encoding="utf-8") as f:
#     meta_stabling = json.load(f)
#
# def handle_stabling(request: ContingencyRequest):
#     # Validate input
#     if len(request.location) != 2:
#         raise HTTPException(400, "Location must include two stations")
#     sta, stb = [s.lower() for s in request.location]
#
#     # Figure out which stabling‐period we want
#     # AM_PEAK / PM_PEAK / OFF_PEAK
#     peak_tag       = classify_time_period(request.time)
#     desired_period = {
#         "AM_PEAK":  "MORNING DEPARTURES",
#         "PM_PEAK":  "AFTERNOON DEPARTURES",
#         "OFF_PEAK": "OTHER"
#     }[peak_tag]
#     # Always accept the special "MORNING/AFTERNOON ARRIVALS" as well
#     acceptable_periods = {desired_period, "MORNING/AFTERNOON ARRIVALS"}
#
#     # Semantic FAISS lookup
#     query = f"{sta} {stb} SECTION E TRAIN STABLING {desired_period}"
#     qvec  = get_embedding(query)
#     D, I  = stabling_index.search(qvec, 20)
#     hits  = [
#         {"meta": meta_stabling[idx], "score": float(D[0][i])}
#         for i, idx in enumerate(I[0])
#     ]
#
#     # Keep only those in one of our acceptable periods
#     hits = [h for h in hits if h["meta"]["period"] in acceptable_periods]
#
#     # If that yields nothing mentioning our station, fallback to scanning ALL meta
#     def mentions_station(plan):
#         text = plan["plan_name"].lower()
#         if sta in text or stb in text:
#             return True
#         for e in plan["entries"]:
#             combined = " ".join([
#                 e.get("departure_time",""),
#                 e.get("origin_destination",""),
#                 e.get("stock",""),
#                 e.get("notes","")
#             ]).lower()
#             if sta in combined or stb in combined:
#                 return True
#         return False
#
#     if not any(mentions_station(h["meta"]) for h in hits):
#         hits = [
#             {"meta": m, "score": None}
#             for m in meta_stabling
#             if m["period"] in acceptable_periods and mentions_station(m)
#         ]
#
#     # Collect all matching entries
#     result_entries = []
#     for hit in hits:
#         plan = hit["meta"]
#         if plan["period"] not in acceptable_periods:
#             continue
#         for e in plan["entries"]:
#             result_entries.append({
#                 "train_code":         e.get("train_code"),
#                 "departure_time":     e.get("departure_time"),
#                 "origin_destination": e.get("origin_destination"),
#                 "stock":              e.get("stock"),
#                 "notes":              e.get("notes"),
#                 "match_score":        hit["score"]
#             })
#
#     return {
#         "status":  "success",
#         "periods_considered": list(acceptable_periods),
#         "stabling": result_entries
#     }
#
#
#
#
# # ----------- Main Route -----------
# @app.post("/get-contingency-plan")
# def get_contingency_plan(request: ContingencyRequest):
#     dispatch_table = {
#         "running_as_booked": handle_running_as_booked,
#         "amended_services": handle_amended_services,
#         "stop_orders": handle_stop_orders,
#         "unit_shortages": handle_unit_shortages,
#         "special_table": handle_special_table,
#         "connectional_matrix":    handle_connectional_matrix,
#         "stabling":             handle_stabling,
#         "general_handler": handle_general_semantic
#     }
#
#     service_text = request.service_type.lower()
#
#     # Regex-based keyword inference
#     if "running_as_booked" in service_text or re.search(r"\brunning\b|\bbooked\b", service_text):
#         handler_key = "running_as_booked"
#     elif "amended_services" in service_text or re.search(r"\bamended\b|\bdiverted\b|\bmodified\b|\bcancelled\b|\bcancel\b|\bcancellation\b", service_text):
#         handler_key = "amended_services"
#     elif "stop_orders" in service_text \
#             or re.search(r"\bstop\b|\bstoppers\b|\bstop\s+orders\b", service_text):
#         handler_key = "stop_orders"
#     elif "unit_shortages" in service_text \
#             or re.search(
#         r"\bunit shortage[s]?\b"
#         r"|\binstructions for unit shortages\b"
#         r"|\bdepot\b",
#         service_text
#     ):
#         handler_key = "unit_shortages"
#     elif re.search(r"\b(?:golden|special|service[s]?|stop\s+orders?)\b", service_text) \
#          or re.search(r"\b(?:heavy\s+loading[s]?|known\s+heavy\s+loadings)\b", service_text):
#         handler_key = "special_table"
#     elif re.search(r"\b(?:connection|connectional|matrix)\b", service_text):
#         handler_key = "connectional_matrix"
#     elif re.search(r"\bstabling\b|\btrain\s+stabling\b", service_text):
#         handler_key = "stabling"
#     else:
#         handler_key = "general_handler"
#
#     return dispatch_table[handler_key](request)
#
#     # Load FAISS D2 index and metadata
#
# #
#
