# Production Deployment Guide

---

## 1. Deploying via Docker Compose

```bash
docker-compose up --build -d
```

---

## 2. Deploying Frontend to Vercel

1. Import the `frontend/` directory into Vercel.
2. Set Root Directory: `frontend`
3. Environment Variables:
   - `NEXT_PUBLIC_API_URL`: URL of deployed FastAPI backend (e.g. `https://api.gamematch.ai`)

---

## 3. Deploying Backend to Railway or Render

1. Root Directory: `backend`
2. Build Command: `pip install -r requirements.txt`
3. Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Set Environment Variables:
   - `DATABASE_URL`: `postgresql+asyncpg://<user>:<pw>@<host>:<port>/<db>`
   - `SECRET_KEY`: `<secure-random-32-byte-hex>`
   - `AI_PROVIDER`: `openai`
   - `OPENAI_API_KEY`: `<your-openai-api-key>`
