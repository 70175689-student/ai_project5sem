# Deployment Guide

## 1. Backend Environment Variables (`backend/.env`)
- `DATABASE_URL`: PostgreSQL connection string (`postgresql+psycopg://...`)
- `JWT_SECRET_KEY`: 32+ character random secret
- `GEMINI_API_KEY`: Google Gemini API key
- `GEMINI_MODELS`: `gemini-3.5-flash-lite,gemini-3.8-flash`
- `TRANSCRIBER`: `gemini` (production) or `whisper` (local CPU)
- `CORS_ORIGINS`: comma-separated allowed frontend URLs
- `SITE_URL`: public frontend URL
- `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`: private R2/Supabase S3 storage (optional; uses local disk if unset)

## 2. Backend Deploy (Docker / Render / Railway / Fly)
1. Build and run `backend/Dockerfile` (includes `ffmpeg`, runs `alembic upgrade head` + `uvicorn` on `$PORT`).
2. Create the first admin:
   ```bash
   python create_admin.py --email admin@example.com --full-name "Admin" --password "strong-password"
   ```

## 3. Frontend Deploy (Vercel)
1. Set `VITE_API_URL` and `VITE_SITE_URL` in Vercel.
2. `frontend/vercel.json` handles SPA routing (`/privacy`, `/terms`, etc.).
