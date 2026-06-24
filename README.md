# CLT Solver — Classical Laminate Theory Analysis

D-matrix precision meets Ashby material intelligence and advanced material recommendations. The most advanced composite laminate solver in your browser.

## Project Structure

```text
MDP/
├── README.md              ← This file
├── api.js                 ← Calculation logic and recommendation engine
├── app.js                 ← Main application logic
├── index.html             ← Landing page
├── materials.json         ← Materials database
├── solver.html            ← Main solver UI
└── style.css              ← Stylesheet
```

## Overview

The CLT Solver is an advanced web application designed for analyzing composite laminates using Classical Laminate Theory. It includes features such as:
- Precision calculations of the ABD matrices
- Material property intelligence based on Ashby charts
- Local deterministic material recommendations based on scenario scoring

## Local Development

To run the project locally with complete backend separation:

### 1. Run the Backend Service (FastAPI)
The backend runs the native XGBoost Ranker model:
```bash
# Install dependencies if needed
pip install fastapi uvicorn xgboost pandas numpy

# Start the backend server on port 9000
python3 app_backend.py
```

### 2. Serve the Frontend Web Application
Serve the root directory using any static web server (e.g. on port 8080):
```bash
# Using Node.js http-server
npx http-server . -p 8080

# Or using Python 3
python3 -m http.server 8080
```

Then, open your browser and navigate to `http://localhost:8080`.
The frontend will automatically communicate with the FastAPI backend at `http://localhost:9000/api/recommend-materials`, falling back to local client-side matching if the backend is not running.

## Material Intelligence Engine

The CLT Solver provides advanced material recommendations using a local deterministic matching engine rather than an external ML API. This ensures instant, offline-capable results without requiring API keys.

- **Scenario-Aware Scoring**: The engine evaluates materials from a curated database (`MATERIAL_DB`) based on the active Ashby scenario. For example, thermal scenarios heavily weight thermal conductivity and cost, while electromagnet scenarios prioritize electrical conductivity.
- **Contextual Matching**: Materials are scored against the user's computed ABD matrices, M1/M2/M3 indices, and effective properties (like E_eff and ρ_eff).
- **Benchmark Comparison**: Materials are ranked based on their performance relative to the current laminate configuration, with heavy penalties applied to materials that fall below the user's current benchmark MSI.
# Project
