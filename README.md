# SolarIQ — Climate-Driven Solar Energy Analytics & Investment Advisor

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel-000000?logo=vercel&logoColor=white)](https://climate-driven-solar-energy-analyti-lac.vercel.app)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![XGBoost](https://img.shields.io/badge/ML-XGBoost%20%2B%20SHAP-10B981)](https://xgboost.readthedocs.io/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61DAFB?logo=react&logoColor=black)](https://react.dev/)

An end-to-end machine learning and explainable AI decision-support system for **solar irradiance forecasting**, **climatic reliability scoring**, and **personalized residential solar investment planning** across **15 Indian cities**, built on daily **NASA POWER** meteorological data (`2019–2024`).

> **Core design principle:** *Predict with uncertainty, explain with SHAP, and size systems for real homes.*  
> Most solar calculators rely on static regional averages and hide prediction uncertainty. SolarIQ pairs **XGBoost** GHI forecasting and **SHAP** feature attribution with **P10 / P50 / P90** irradiance bounds, a **0–100 Reliability Score** (Solar Decision Support Framework — **SDSF**), and **25-year financial ROI modeling** (Residential Solar Investment Advisor — **RSIA**).

---

## Live Demo

- **Web App (SolarIQ):** [https://climate-driven-solar-energy-analyti-lac.vercel.app](https://climate-driven-solar-energy-analyti-lac.vercel.app)

| Landing Page | Cities Explorer (15 Cities Ranked) |
| :---: | :---: |
| ![Landing Page](docs/screenshots/fig_01_landing_page.png) | ![Cities Explorer](docs/screenshots/fig_02_cities_explorer.png) |
| **City Readiness Dashboard (`/readiness/bengaluru`)** | **Personalized Assessment Results (`/results/bengaluru`)** |
| ![Readiness Dashboard](docs/screenshots/fig_03_readiness_dashboard.png) | ![Assessment Results](docs/screenshots/fig_04_assessment_results.png) |

---

## Key Results (Verified)

### 1. Held-Out Temporal Test Set (`2023–2024`, `10,965` rows)
Trained on `2019–2022` (`21,900` rows) and evaluated on unseen `2023–2024` daily observations across all 15 cities using `31` extended features ([`outputs/nb08_model_comparison.csv`](outputs/nb08_model_comparison.csv), [`outputs/nb08_meta.json`](outputs/nb08_meta.json)):

| Model | Train $R^2$ | Test $R^2$ | Test RMSE (`kWh/m²/d`) | Test MAE (`kWh/m²/d`) | Test MAPE |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Linear Regression | `0.8167` | `0.8297` | `0.5965` | `0.4439` | `12.07%` |
| Ridge Regression | `0.8167` | `0.8297` | `0.5965` | `0.4439` | `12.07%` |
| Random Forest | `0.9184` | `0.8602` | `0.5404` | `0.3938` | `11.20%` |
| **XGBoost (`max_depth=6`, `n_estimators=200`, `lr=0.05`)** | **`0.9167`** | **`0.8831`** | **`0.4941`** | **`0.3583`** | **`9.71%`** |

### 2. Top Predictive Drivers ([`outputs/nb08_feature_importance.csv`](outputs/nb08_feature_importance.csv))
- `GHI_7DAY_MEAN` (`43.7%` normalized importance) — 7-day rolling irradiance momentum
- `GHI_LAG1` (`13.2%`) — prior-day Global Horizontal Irradiance
- `CLOUD_AMT` (`7.8%`) — total cloud cover percentage
- `MONTH_COS` (`6.0%`) & `IS_MONSOON` (`4.6%`) — cyclical seasonality and monsoon regime

### 3. 15-City SDSF & RSIA Summary ([`sdsf_city_dashboard.csv`](backend/data/sdsf_city_dashboard.csv), [`solar_investment_advisor_results.csv`](backend/data/solar_investment_advisor_results.csv))
- **Highly Suitable / Highly Recommended:** **Bengaluru** (`5.272` kWh/m²/d Mean GHI, `81.1` Reliability Score, `3.7` yr payback) and **Hyderabad** (`5.033` kWh/m²/d, `79.5` Reliability Score, `3.8` yr payback).
- **Suitable / Recommended (9 cities):** Ahmedabad (`5.285`), Kochi (`5.266`), Mangalore (`5.134`), Jaipur (`5.115`), Mumbai (`5.076`), Chennai (`5.066`), Bhopal (`4.965`), Pune (`4.921`), Bhubaneswar (`4.614`).
- **Moderately Suitable / Consider Carefully (4 cities):** Chandigarh (`5.064`, Low confidence), Delhi (`4.680`, Low confidence), Kolkata (`4.368`), Guwahati (`4.297`).

---

## How the Pipeline Works

```mermaid
flowchart LR
    A[NASA POWER API<br/>15 Cities, 2019-2024] --> B[VIF Audit & Feature Eng.<br/>31 Extended Features]
    B --> C[XGBoost Regressor<br/>Test R2 = 0.8831]
    C --> D[SHAP TreeExplainer<br/>Global & City Attribution]
    C --> E[SDSF Engine<br/>P10/P50/P90 & Reliability 0-100]
    E --> F[RSIA Advisor<br/>kW Sizing, Payback & 25-Yr ROI]
    D & E & F --> G[FastAPI Backend<br/>5 REST Routers]
    G --> H[React + Vite UI<br/>SolarIQ Web App]
```

1. **Data Collection & Feature Engineering (`data_collection.py`, `notebooks/01`–`06`):** Fetches daily NASA POWER weather & irradiance data for 15 Indian cities, resolves multicollinearity via VIF rounds (dropping redundant `T2M` and `T2M_MIN`), and builds `31` features including `TEMP_RANGE`, `log1p_PREC`, `WIND_CLOUD`, cyclical month encodings, lag features (`GHI_LAG1`, `GHI_7DAY_MEAN`), and city one-hot indicators.
2. **ML Forecasting & SHAP Explainability (`notebooks/07`–`10`):** Benchmarks Linear, Ridge, Random Forest, and XGBoost on a strict temporal split (`2019–2022` train, `2023–2024` test) and explains predictions globally and per city with `shap.TreeExplainer` ([`outputs/nb09_shap/`](outputs/nb09_shap/)).
3. **Solar Decision Support Framework (`notebooks/11`, `backend/services/readiness_service.py`):** Computes conservative/base/optimistic (`P10`/`P50`/`P90`) GHI percentiles, climatic Reliability Scores (`0–100`), prediction confidence tiers (`High`, `Medium`, `Low`), and city suitability ratings.
4. **Residential Solar Investment Advisor (`notebooks/12`, `backend/services/advisor_service.py`):** Sizes rooftop systems (`kW`) from monthly electricity bill, roof area, and budget inputs, projecting Year-1 generation, payback years, and 25-year net benefit in INR, served via FastAPI (`/api/health`, `/api/cities`, `/api/readiness`, `/api/advisor`, `/api/methodology`) to the React + TypeScript frontend.

---

## Repository Structure

```
Climate-Driven-Solar-Energy-Analytics/
├── data_collection.py                 # NASA POWER ingestion script for 15 Indian cities
├── src/data_collection/               # Modular NASA fetcher utilities
├── notebooks/                         # End-to-end ML workflow (NB01 collection → NB12 RSIA)
├── outputs/                           # Trained models, scalers, SHAP plots, SDSF & RSIA CSVs
├── backend/
│   ├── main.py                        # FastAPI app wiring, lifespan CSV loader & CORS
│   ├── api/                           # health, cities, readiness, advisor, methodology routers
│   ├── services/                      # Business logic for SDSF & RSIA calculations
│   ├── schemas/                       # Pydantic request/response models
│   ├── data/                          # Precomputed SDSF & RSIA city baselines
│   └── tests/                         # 99 pytest integration tests across 5 test modules
├── frontend/
│   ├── src/pages/                     # Landing, Cities Explorer, Readiness, Assessment, Results, Methodology
│   ├── src/features/                  # Feature hooks & UI modules (advisor, cities, readiness, methodology)
│   └── package.json                   # React 18, Vite 5, TypeScript, Tailwind CSS, Recharts
├── docs/                              # Architecture specs, dataset schema, methodology & screenshots
└── requirements.txt                   # Python dependencies
```

---

## Quickstart (Local)

### 1. Backend (FastAPI)

```bash
git clone https://github.com/khyatikalia/Climate-Driven-Solar-Energy-Analytics.git
cd Climate-Driven-Solar-Energy-Analytics

pip install -r requirements.txt
cd backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

API docs will be available at `http://localhost:8000/docs`.

### 2. Frontend (React + Vite)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

### Run Backend Tests

```bash
cd backend
pytest -v
```
*(Covers `99` test cases across `test_health.py`, `test_cities.py`, `test_readiness.py`, `test_advisor.py`, and `test_methodology.py`.)*

---

## Known Limitations

- **Cold-start latency on hosted backend:** When the deployed backend wakes from sleep, the first API request may take ~10–15 seconds before responding.
- **SPA deep-link refreshes:** On the hosted Vercel frontend, refreshing or opening sub-routes like `/cities` directly may return a 404; navigate from `/` via the top bar links.
- **15-city baseline scope:** City readiness and investment baselines are precomputed for 15 major Indian cities using `2019–2024` NASA POWER historical data.
