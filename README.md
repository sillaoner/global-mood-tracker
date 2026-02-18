# Global Mood Tracker (WORLD PULSE)

A full-stack real-time sentiment dashboard that ingests global RSS news feeds, scores headline tone with NLP, and visualizes results on an interactive 3D globe with country and global headline streams.

## Stack

- Backend: FastAPI, feedparser, transformers (`distilbert-base-uncased-finetuned-sst-2-english`), VADER fallback, APScheduler
- Frontend: React (Vite), Tailwind CSS, `react-globe.gl`
- Fonts: Space Mono (headline), DM Sans (body)

## Project Structure

```text
global-mood-tracker/
├── backend/
│   ├── __init__.py
│   ├── main.py
│   ├── fetcher.py
│   ├── fallback_headlines.json
│   ├── analyzer.py
│   ├── scheduler.py
│   ├── cache.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   ├── components/
│   │   │   ├── Globe.jsx
│   │   │   ├── HeadlineFeed.jsx
│   │   │   ├── TopBar.jsx
│   │   │   ├── HeadlineCard.jsx
│   │   │   ├── SpotlightHeadline.jsx
│   │   │   └── TickerBar.jsx
│   │   ├── hooks/
│   │   │   └── useMoodData.js
│   │   └── utils/
│   │       └── sentiment.js
│   ├── package.json
│   └── vite.config.js
├── netlify.toml
├── render.yaml
├── .env.example
└── README.md
```

## Setup

### 1) Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd ..
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Backend runs on `http://localhost:8000`.

### 2) Frontend

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:5173` and proxies `/api` to backend.

## Free Deployment (Netlify + Render)

Netlify free plan is ideal for the frontend. FastAPI backend should run on a Python host (Render free web service).

### 1) Deploy backend to Render (free)

1. Push this repo to GitHub.
2. In Render, create a new Blueprint and select this repo.
3. Render reads `/render.yaml` and creates `global-mood-tracker-api`.
4. After deploy, verify:
   - `https://<render-service>.onrender.com/api/health`
   - `https://<render-service>.onrender.com/api/source-health`
5. In Render env vars, set:
   - `CORS_ORIGINS=https://<your-netlify-site>.netlify.app`
   - Optional: `USE_TRANSFORMER=true`, `ENABLE_BUNDLED_FALLBACK=true`

### 2) Deploy frontend to Netlify (free)

1. In Netlify, import the same GitHub repo.
2. Netlify auto-detects `/netlify.toml`:
   - Base directory: `frontend`
   - Build command: `npm run build`
   - Publish directory: `dist`
3. Add Netlify environment variable:
   - `VITE_API_BASE_URL=https://<render-service>.onrender.com`
4. Deploy and open your `*.netlify.app` URL.

### 3) Verify

1. Open `https://<your-netlify-site>.netlify.app`.
2. Check globe and headline feed loads.
3. If live RSS is blocked, backend reports `using_bundled_fallback: true` in `/api/health`.

## Run Order

1. Start backend.
2. Start frontend.
3. Open `http://localhost:5173` and verify globe renders.
4. Confirm RSS headlines are visible in Global tab and bottom ticker.
5. Click a country on globe and verify country-specific feed loads.

## Environment Variables

Copy `.env.example` and customize as needed:

- `CORS_ORIGINS`: comma-separated frontend origins (`*` by default)
- `CACHE_FILE`: JSON cache path for stale-first startup
- `USE_TRANSFORMER`: `true/false` to enable transformer sentiment (default `true` with VADER fallback)
- `RSS_REFRESH_MINUTES`: scheduler interval (default `10`)
- `ENABLE_BUNDLED_FALLBACK`: `true/false` to serve bundled headlines when all live feeds fail
- `FEED_MAX_COUNTRIES`: how many countries to include in refresh cycle (default `55`)
- `FEED_COUNTRIES`: optional country allow-list (`US,GB,DE,IN,JP`)
- `FEED_TIMEOUT_SEC`: per-request timeout for RSS fetches (default `10`)
- `FEED_INSECURE_SSL`: set `true` only if your host requires insecure SSL handling
- `VITE_API_BASE_URL`: optional explicit API base URL for frontend

## API Endpoints

- `GET /api/global-mood`
- `GET /api/countries`
- `GET /api/country/{country_code}`
- `GET /api/source-health`
- `GET /api/health`

## Notes

- First load is stale-safe: cached JSON data is loaded if available.
- RSS refresh runs every 10 minutes in the background.
- Frontend polls backend every 5 minutes.
- Backend now fetches a broad global country set (Americas, Europe, Africa, Middle East, Asia, Oceania) using multi-candidate RSS strategy.
- If transformer model cannot run, sentiment scoring falls back to VADER automatically.
- If all live feeds fail (DNS/network), backend serves bundled fallback headlines and reports it in health endpoints.
