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

To run the project locally, simply serve the directory using any static web server. For example:

```bash
# Using Python 3
python3 -m http.server 8000

# Using Node.js
npx serve .
```

Then, open your browser and navigate to the provided local URL (e.g., `http://localhost:8000`).

## Material Intelligence Engine

The CLT Solver provides advanced material recommendations using a local deterministic matching engine rather than an external ML API. This ensures instant, offline-capable results without requiring API keys.

- **Scenario-Aware Scoring**: The engine evaluates materials from a curated database (`MATERIAL_DB`) based on the active Ashby scenario. For example, thermal scenarios heavily weight thermal conductivity and cost, while electromagnet scenarios prioritize electrical conductivity.
- **Contextual Matching**: Materials are scored against the user's computed ABD matrices, M1/M2/M3 indices, and effective properties (like E_eff and ρ_eff).
- **Benchmark Comparison**: Materials are ranked based on their performance relative to the current laminate configuration, with heavy penalties applied to materials that fall below the user's current benchmark MSI.
# Project
