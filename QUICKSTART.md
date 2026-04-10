# 🚀 Huddle v2.3 — Quick Start Guide

## Project Structure

```
huddle/
├── backend/                    # FastAPI Python backend
│   ├── server.py               # Main API (all endpoints)
│   ├── config.py               # Environment configuration
│   ├── storage.py              # S3/MongoDB storage abstraction
│   ├── pdf_builder.py          # ReportLab PDF generation
│   ├── requirements.txt        # Python dependencies
│   ├── .env                    # Local environment (DO NOT COMMIT)
│   ├── .env.example            # Template for .env
│   ├── pytest.ini              # Test configuration
│   └── tests/
│       ├── conftest.py         # Pytest fixtures
│       ├── test_auth.py        # Auth test suite
│       └── test_work_orders.py # Work order test suite
│
├── frontend/                   # React + Vite frontend
│   ├── package.json
│   ├── vite.config.ts          # Vite + PWA config
│   ├── tailwind.config.js
│   ├── index.html
│   ├── public/
│   │   ├── manifest.json       # PWA manifest
│   │   ├── service-worker.js   # Offline PWA
│   │   └── offline.html        # Offline fallback page
│   └── src/
│       ├── main.tsx            # React entry point
│       ├── App.tsx             # App + auth context + routing
│       ├── index.css           # Tailwind + CSS variables
│       ├── components/
│       │   ├── SignaturePad.jsx # DocuSign-style signature
│       │   └── ui/             # shadcn/ui components
│       ├── pages/
│       │   └── NewWorkOrderPage.jsx  # 5-step WO wizard
│       ├── hooks/
│       │   └── useTimer.js     # Live debrief timer
│       └── utils/
│           └── offlineDB.js    # IndexedDB offline storage
│
├── Dockerfile                  # Multi-stage production build
├── docker-compose.yml          # Dev stack (MongoDB + backend + frontend)
├── docker-compose.prod.yml     # Production stack
├── Makefile                    # Convenience commands
├── railway.toml                # Railway.app deployment
├── render.yaml                 # Render.com deployment
└── QUICKSTART.md               # This file
```

---

## Option 1: Local Development (Fastest)

### Prerequisites
- Python 3.10+ and pip
- Node.js 18+ and npm
- MongoDB running locally (or use Docker)

### Step 1 — Start MongoDB
```bash
# Using Docker (easiest):
docker run -d -p 27017:27017 --name mongo mongo:7

# Or install MongoDB locally: https://www.mongodb.com/docs/manual/installation/
```

### Step 2 — Backend Setup
```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment (already pre-configured for local dev)
# Edit .env if you need to change MongoDB URL or JWT secret

# Start backend
uvicorn server:app --reload --host 0.0.0.0 --port 8000
```

✅ Backend API: http://localhost:8000/api/health

### Step 3 — Frontend Setup (new terminal)
```bash
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev
```

✅ Frontend: http://localhost:5173

---

## Option 2: Docker Compose (Recommended)

```bash
# Start full dev stack (MongoDB + backend + frontend)
docker-compose up --build

# Services:
# - Frontend:  http://localhost:5173
# - Backend:   http://localhost:8000
# - API docs:  http://localhost:8000/docs
# - MongoDB:   localhost:27017
```

---

## Option 3: Production Build

```bash
# Build frontend first
cd frontend && npm run build && cd ..

# Run production stack
docker-compose -f docker-compose.prod.yml up --build -d
```

✅ App served at http://localhost:8000 (frontend + API combined)

---

## Running Tests

```bash
cd backend
pytest -v
# or with coverage:
pytest --cov=. --cov-report=term-missing
```

**Requirements for tests:**
- MongoDB running at `localhost:27017` (or set `TEST_MONGO_URL` env var)

---

## API Documentation

Once backend is running:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **Health check**: http://localhost:8000/api/health

---

## Key API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | Register new user |
| POST | `/api/auth/login` | Login |
| GET | `/api/auth/me` | Current user |
| POST | `/api/workorders` | Create work order |
| GET | `/api/workorders` | List work orders |
| GET | `/api/workorders/{id}` | Get work order |
| PUT | `/api/workorders/{id}` | Update work order |
| POST | `/api/workorders/{id}/photos` | Upload photo |
| GET | `/api/workorders/{id}/pdf` | Download PDF |
| POST | `/api/workorders/{id}/signature` | Save signature |
| POST | `/api/workorders/{id}/send-email` | Send email |
| POST | `/api/ocr/scan` | Scan equipment label |
| GET | `/api/stats/dashboard` | Dashboard stats |
| GET | `/api/health` | Health check |

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `MONGO_URL` | `mongodb://localhost:27017` | MongoDB connection |
| `DB_NAME` | `huddle` | Database name |
| `JWT_SECRET` | *(required in prod)* | JWT signing key |
| `CORS_ORIGINS` | `http://localhost:5173` | Allowed origins |
| `SMTP_HOST` | *(optional)* | SMTP for email |
| `AWS_ACCESS_KEY_ID` | *(optional)* | S3 photo storage |

---

## Deploy to Railway

```bash
# Install Railway CLI
npm install -g @railway/cli

# Login and deploy
railway login
railway init
railway up
```

Set environment variables in Railway dashboard:
- `MONGO_URL` — from Railway MongoDB plugin
- `JWT_SECRET` — generate: `python -c 'import secrets; print(secrets.token_urlsafe(64))'`
- `CORS_ORIGINS` — your frontend URL
- `ENV` — `production`

---

## Fixes Applied in v2.3

1. ✅ **File organization** — all files placed in correct directories
2. ✅ **`env.txt` → `.env`** — server.py now loads from standard `.env`
3. ✅ **CORS origins** — strips whitespace, defaults to localhost:5173 for Vite
4. ✅ **Frontend build path** — supports both Vite (`/dist`) and CRA (`/build`)
5. ✅ **Tailwind CSS** — proper dark theme CSS variables configured
6. ✅ **App.tsx** — auth context, routing, dashboard page created
7. ✅ **shadcn/ui components** — Button, Input, Label, Textarea, Badge, Switch, Select
8. ✅ **vite.config.ts** — PWA plugin, path aliases, API proxy
9. ✅ **package.json** — all dependencies declared
10. ✅ **pytest.ini** — test configuration for pytest-asyncio
11. ✅ **`tests/__init__.py`** — Python package marker
12. ✅ **Docker** — multi-stage build supporting Vite output
13. ✅ **docker-compose.yml** — full dev + prod stack
14. ✅ **Makefile** — convenience commands
