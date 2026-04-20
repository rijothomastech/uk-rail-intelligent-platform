# Backend Scripts for Chatbot (Context/connection Handler, NLP, Reasoning Engine, Ticket Booking, Delay Prediction, Operational Events)

This package contains the core chatbot system files and tests.

---

## Features

- Context/connection handler - main.py
- NLP - NLPE.py
- Reasoning Engine - REngine.py
- Ticket Booking - booking.py, feed_access.py
- Train delay - train_delay.py, journey_predict.py
- Operational Events sub-engine for Contingency Plans - operational_events.py
- Util functions - in utils subfolder
- Tests - in tests subfolder

---

## Setup Instructions

### 1. Clone the Repository

```bash
git clone <your-repository-url>
cd <your-repository-folder>
```

### 2. Install Dependencies
```bash
pip install fastapi
pip install pydantic
pip install wit
pip install experta
pip install sentence_transformers
pip install openmeteo_requests
pip install uvicorn
```

## Run the package through Uvicorn or Python Debugger
```bash
uvicorn main:app --host 127.0.0.1 --port 8000
```

The system will be available at:
http://localhost:8000

Once the server is running, refresh the web app on http://localhost:5173 to open the websockets connection.