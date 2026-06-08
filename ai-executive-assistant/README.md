# AI Executive Assistant

An AI-powered executive assistant (similar in spirit to Google Workspace + AI Studio) that connects to **Gmail**, **Google Calendar**, and **Google Contacts** to summarize mail, prioritize inbox items, schedule meetings from email, send WhatsApp alerts for critical messages, and run autonomous agents in the background.

## Features

| Feature | Description |
|---------|-------------|
| **Email intelligence** | Summarize, classify, and score emails by priority (0–100) |
| **Smart scheduling** | Detect meeting requests in mail and book calendar slots |
| **Daily briefings** | AI-curated morning summaries |
| **WhatsApp alerts** | Twilio-based alerts for high-priority / missed emails |
| **10 AI agents** | Email, calendar, contacts, orchestrator, and specialized agents |
| **Real-time UI** | WebSocket notifications, dashboard, inbox, tasks, analytics |

## Quick start (local development)

### 1. Prerequisites

- Python 3.11+
- Node.js 18+
- Optional: Docker (for PostgreSQL, Redis, ChromaDB)

### 2. Setup

```bash
cd ai-executive-assistant
make setup
```

Edit `.env` in this folder with your API keys (see `.env.example`).

**Required for Google login:**

1. Create a project at [Google Cloud Console](https://console.cloud.google.com/)
2. Enable Gmail, Calendar, People (Contacts), and Drive APIs
3. Create OAuth 2.0 credentials (Web application)
4. Add redirect URI: `http://localhost:8000/api/auth/google/callback`
5. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env`

**Optional:** `GEMINI_API_KEY` (AI features), Twilio credentials (WhatsApp).

### 3. Run (two terminals)

**Terminal 1 — backend (required):**

```bash
make dev-backend
```

API docs: http://localhost:8000/api/docs

**Terminal 2 — frontend:**

```bash
make dev-frontend
```

Open the URL shown in the terminal (usually http://localhost:5173).

> If Vite uses port **5174** instead, set `FRONTEND_URL=http://localhost:5174` in `.env` so OAuth redirect works after login.

### 4. Docker (full stack)

```bash
make docker-up
```

Starts PostgreSQL, Redis, ChromaDB, backend, Celery workers, and frontend.

## Troubleshooting

| Error | Fix |
|-------|-----|
| "Cannot reach the backend API at localhost:8000" | Run `make dev-backend` in a separate terminal |
| "Google OAuth is not configured" | Replace placeholder values in `.env` with real Google credentials |
| OAuth redirect goes to wrong port | Match `FRONTEND_URL` in `.env` to your Vite port |
| PostgreSQL connection errors | Start Docker postgres or rely on automatic SQLite fallback for dev |

## Project structure

```
ai-executive-assistant/
├── backend/          FastAPI API, agents, workers
├── frontend/         React + Vite dashboard
├── nginx/            Production reverse proxy
├── docker-compose.yml
├── Makefile
└── .env              Shared config (loaded by backend automatically)
```

## Tests

```bash
make test
```
