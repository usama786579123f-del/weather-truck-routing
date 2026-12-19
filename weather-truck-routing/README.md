# Weather-Aware Truck Routing

Plan a truck trip between two cities, compare **three route options**, and see the weather risk at the hour the truck actually reaches each point. The app recommends the route with the least dangerous weather for the load being hauled.

* **Frontend:** React (Vite) + Leaflet (react-leaflet)
* **Backend:** Django + Django REST Framework, one endpoint: `POST /api/plan`
* **No paid services and no API keys anywhere.**

## Project structure

```
weather-truck-routing/
├── README.md
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── config/            settings.py (env vars, CORS, cache), urls.py, wsgi.py
│   └── routing/
│       ├── risk.py        pure risk functions (thresholds + load rules)
│       ├── geo.py         distance, 25-mile checkpoints, detour via-points
│       ├── services.py    Open-Meteo geocoding/forecast + OSRM clients, unit conversion
│       ├── planner.py     orchestration + route recommendation
│       ├── views.py       POST /api/plan (validation, JSON errors), GET /api/health
│       └── test_*.py      17 unit/API tests
└── frontend/
    ├── package.json, vite.config.js, index.html, .env.example
    └── src/
        ├── main.jsx, App.jsx, api.js, lib.js, styles.css
        └── components/    PlanForm, MapView, ForecastSlider, RouteCards
```

## Run locally

**Backend** (Python 3.10+):

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py test              # run the tests
python manage.py runserver         # http://localhost:8000
```

**Frontend** (Node 18+), in a second terminal:

```bash
cd frontend
cp .env.example .env               # VITE_API_URL=http://localhost:8000
npm install
npm run dev                        # http://localhost:5173
```

## APIs used

| Purpose | API | Key? |
|---|---|---|
| City name -> coordinates and time zone | Open-Meteo Geocoding (`geocoding-api.open-meteo.com`) | none |
| 3 route options | OSRM public server (`router.project-osrm.org`, `alternatives=3`) | none |
| Hourly wind, rain, snow forecast | Open-Meteo Forecast (`api.open-meteo.com`) | none |
| Map tiles | OpenStreetMap | none |

## How it works

1. Both cities are geocoded. "City, ST" works (e.g. `Dallas, TX`); the part after the comma picks the right match.
2. OSRM returns up to 3 routes. If it returns fewer, a **via-point** is placed beside the middle of the first route (15%, 30%, then 50% of the trip length, left then right) and OSRM routes through it. Routes that are near-identical (within 1% of distance and time) are only used as a last resort, so you always get 3.
3. **Checkpoints** are placed at mile 0, 25, 50, ... and at the destination.
4. Arrival time at a checkpoint = departure time + route duration x (miles so far / total miles). The forecast for that **hour** is used. Current weather is never used.
5. Each checkpoint gets a risk level; each route is scored; one route is recommended.
6. The heat map and slider use risk values for hours 0-48 after departure that come back in the same response, so moving the slider never calls an API.

### Units

Open-Meteo is requested in its default metric units and converted explicitly in `routing/services.py`:
wind km/h x 0.621371 = mph, rain mm / 25.4 = in/hr, snow cm / 2.54 = in/hr. Rain is `rain + showers`.

### Risk logic (`routing/risk.py`)

| Level | Wind (mph) | Rain (in/hr) | Snow (in/hr) |
|---|---|---|---|
| Low | < 25 | < 0.10 | < 0.5 |
| Moderate | 25-34 | 0.10-0.25 | 0.5-1.0 |
| High | 35-44 | 0.25-0.50 | 1.0-2.0 |
| Severe | 45-54 | 0.50-1.00 | 2.0-3.0 |
| No Travel | >= 55 | > 1.00 | > 3.0 |

The checkpoint's weather level is the **worst of the three**. Load rules are then applied on top (they can only raise the level):

* wind >= 55 mph -> No Travel for any load
* wind 45-54 mph and load > 30,000 lb -> No Travel
* wind 35-44 mph and load > 40,000 lb -> Severe

### Recommendation

Routes are ranked by, in this order: fewest **Severe miles**, then fewest **High miles**, then lowest **average risk**, then shortest **travel time**. The one-line reason names the first criterion that separated the winner from the rest.

### Choices I made where the spec was open

* **Overlapping range edges:** a value reaches a band at its lower bound (wind 35 = High, rain 0.25 = High). Rain > 1.00 and snow > 3.0 are strictly greater, as written, so exactly 1.00 in/hr is still Severe.
* **Miles per checkpoint:** each checkpoint represents the stretch halfway to its neighbours. "Severe miles" counts Severe **and** No Travel miles; "High miles" counts High only.
* **Average risk:** mileage-weighted mean of levels (Low = 0 ... No Travel = 4), shown as the nearest level name.
* **Time zone:** departure time is read as local time at the origin; all times on screen are in that zone.
* **Forecast window:** departure up to 13 days ahead (Open-Meteo forecasts reach 16 days). The slider's hour 0 is departure.
* **Travel time** is OSRM's car-profile estimate; it does not model truck speed limits or rest breaks.
* Heavier-than-spec details: route geometry uses OSRM's simplified overview to keep the response small.

## Deployment

### Backend on Render (free web service)

1. Push the repo to GitHub. In Render: **New -> Web Service**, pick the repo.
2. Settings: **Root Directory** `backend`, **Runtime** Python 3,
   **Build Command** `pip install -r requirements.txt`,
   **Start Command** `gunicorn config.wsgi:application --timeout 120`.
3. Environment variables:

| Variable | Value |
|---|---|
| `SECRET_KEY` | a long random string |
| `DEBUG` | `False` |
| `ALLOWED_HOSTS` | `your-service.onrender.com` |
| `CORS_ALLOWED_ORIGINS` | `https://your-app.vercel.app` (no trailing slash; comma-separate several) |
| `PYTHON_VERSION` | `3.12.7` |

The free tier sleeps after inactivity, so the first request can take ~30-60 s. Check `https://your-service.onrender.com/api/health`.

### Frontend on Vercel

1. In Vercel: **Add New -> Project**, import the repo, set **Root Directory** to `frontend` (framework preset: Vite).
2. Add the environment variable `VITE_API_URL` = `https://your-service.onrender.com` (no trailing slash).
3. Deploy. Then put the final Vercel URL into `CORS_ALLOWED_ORIGINS` on Render and redeploy the backend.

`VITE_` variables are read at build time, so redeploy the frontend after changing it.
