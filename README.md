# AI-Powered Rail Intelligence Platform

An intelligent rail assistant built using Python and FastAPI that helps users find cheaper train travel options, predicts journey delays, and retrieves disruption contingency guidance from railway planning documents using semantic search.

This project combines three major capabilities in one platform:

1. **Cheapest Ticket Assistance**  
   Supports users in identifying cost-effective train ticket options.

2. **Train Delay Prediction**  
   Builds an end-to-end delay prediction pipeline using engineered journey-level features and benchmarks traditional machine learning models alongside sequence-based Transformer models to capture delay propagation across stations.

3. **Rail Disruption Contingency Retrieval**  
   Uses FAISS and OpenAI embeddings to semantically search structured railway disruption documents and return relevant contingency plans, amended services, stop orders, and operational guidance.

---

## Project Overview

Rail operations are affected by delays, service changes, and disruption scenarios that can impact travel decisions in real time. This platform was designed to bring together ticket intelligence, predictive analytics, and disruption planning into a single API-driven solution.

The system processes railway datasets and contingency documents, converts them into searchable semantic chunks, generates embeddings, and indexes them using FAISS for fast retrieval. At runtime, user inputs such as station names, travel context, disruption type, and delays are transformed into intelligent responses through a combination of machine learning, semantic search, and rule-based logic.

---

## Key Features

- Intelligent chatbot experience for rail assistance
- Cheapest train ticket support
- End-to-end train delay prediction pipeline
- Journey-level feature engineering for better delay modelling
- Benchmarking of traditional ML models and Transformer-based sequence models
- Semantic retrieval of railway contingency plans
- FastAPI-based modular backend
- FAISS-powered vector similarity search
- OpenAI embeddings for contextual document matching
- Rule-based filtering for peak and off-peak disruption handling
- Structured JSON responses for downstream integration

---

## How It Works

### 1. Ticket Assistance
The assistant helps users explore lower-cost train ticket options based on travel-related inputs.

### 2. Delay Prediction
The delay prediction pipeline uses engineered journey-level features such as previous delay patterns, station order, route progression, and temporal context to estimate likely arrival delays. Traditional machine learning models were benchmarked against sequence-based Transformer models to better understand how delay propagates across stations in a journey.

### 3. Contingency Search System
Railway planning documents such as stop orders, amended services, heavy loading rules, golden services, and contingency instructions are transformed into semantically meaningful chunks. These chunks are embedded using OpenAI's `text-embedding-3-small` model and stored in FAISS indexes for fast nearest-neighbour retrieval.

When a user submits a disruption-related query, the system:
- converts the request into natural language
- generates an embedding for the query
- retrieves the most relevant document chunks from FAISS
- parses metadata and structured instructions
- applies business rules
- returns a clean context-aware response

---

## Tech Stack

- **Python**
- **FastAPI**
- **FAISS**
- **OpenAI Embeddings**
- **NumPy**
- **Pandas**
- **Scikit-learn**
- **PyTorch**
- **Transformer models**
- **NLP / Semantic Search**

---

## Core Use Cases

- Help users make better rail travel decisions
- Identify cheaper travel options
- Predict delay impact before and during journeys
- Support disruption-aware routing and planning
- Retrieve operational contingency plans dynamically
- Reduce dependency on hardcoded railway lookup rules

---

## Architecture Summary

The platform consists of three main layers:

### A. API Layer
FastAPI endpoints accept user inputs such as:
- origin and destination
- disruption type
- expected delay
- service time or journey context

### B. Intelligence Layer
This layer includes:
- ticket support logic
- delay prediction models
- semantic search over contingency plans
- rule-based business logic for train classification and filtering

### C. Retrieval Layer
This layer stores:
- D2 transport instructions and policies
- D3 structured disruption and contingency plans
- precomputed embeddings
- FAISS vector indexes
- metadata for chunk reconstruction

---

## Example Capabilities

- Return relevant contingency actions for a delayed or disrupted route
- Predict expected delays using journey history and station sequence
- Retrieve amended services and stop orders from disruption plans
- Provide travel assistance through a chatbot-style interface

---

