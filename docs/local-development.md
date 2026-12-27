# Local Development Guide

---

## 1. Prerequisites

- Python 3.10+ (tested on Python 3.12 & 3.14)
- Node.js 18+ (tested on Node v20 / v24) & npm
- Docker (optional for PostgreSQL / Redis)

---

## 2. Setting Up Backend

```bash
# In project root:
python -m venv venv
.\venv\Scripts\activate  # Windows
# source venv/bin/activate # Linux/Mac

pip install -r backend/requirements.txt

# Run migrations & seed data
$env:PYTHONPATH="backend"
python backend/app/seed/seed_db.py

# Start FastAPI server
uvicorn app.main:app --app-dir backend --reload --port 8000
```

---

## 3. Setting Up Frontend

```bash
# In frontend directory:
cd frontend
npm install
npm run dev
```
Open [http://localhost:3000](http://localhost:3000) in your browser.

---

## 4. Test User Credentials for Instant Testing

| Email | Password | Persona Archetype |
| :--- | :--- | :--- |
| `storylover@gamematch.ai` | `password123` | Story & Lore Enthusiast |
| `hardcore@gamematch.ai` | `password123` | Hardcore Competitor |
| `cozygamer@gamematch.ai` | `password123` | Cozy & Casual Gamer |
