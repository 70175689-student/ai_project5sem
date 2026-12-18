# Architecture

```mermaid
flowchart LR
    B[Browser / PWA / Android] -->|HTTPS / REST| FE[React + Vite Frontend]
    FE -->|API Requests + JWT| API[FastAPI Backend]
    API -->|SQLAlchemy + Alembic| DB[(SQLite / PostgreSQL)]
    API -->|Private Files / Signed URLs| ST[(Local Disk / S3 R2)]
    API -->|Audio & Transcripts| AI[Google Gemini / Whisper]
    API -->|fpdf2 + Noto Naskh Arabic| PDF[Notebook PDF Export]
```
