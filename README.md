# Classmate AI

Classroom lecture recording, transcript-only study notes, and multilingual study tools grounded in your teacher's words.

## Screenshots
Screenshots are stored in `docs/screenshots/`.

## Features
- Classroom creation with join codes, Copy/Share actions, and role-based access (`teacher`, `student`, `admin`)
- Browser audio recording (Wake Lock, auto-stop timer, local backup) and audio/video/document uploads
- Transcription with Google Gemini or local `faster-whisper` in English, Urdu, and Roman Urdu / Mixed
- Structured notes, announcements, MCQs, flashcards, revision questions, and Q&A citing transcript segments only
- Notebook-style PDF export with right-to-left Urdu support (`NotoNaskhArabic-Regular.ttf`)
- Light, Dark, and System themes, `/privacy`, `/terms`, and private `My Files`

## How It Works
1. **Record or upload**: Teachers record in the browser or upload lecture audio.
2. **Transcribe**: Audio is transcribed with timestamps and saved without altering the original audio.
3. **Review**: Teachers edit transcript segments, cleaned transcripts, and structured notes.
4. **Publish**: Teachers approve and publish lectures to their classroom.
5. **Study**: Students read notes, click timestamps to play audio, use study tools, and download PDFs.

## Tech Stack
- **Backend**: FastAPI, Python 3.14, SQLAlchemy, Alembic, SQLite (dev) / PostgreSQL (prod), `fpdf2`, `httpx`
- **Frontend**: React, TypeScript, Vite, Tailwind CSS, Capacitor Android

## Architecture and Project Structure
See [docs/architecture.md](docs/architecture.md) for the system diagram.

```text
classmate-ai/
├── backend/
│   ├── alembic/              # Database migrations
│   ├── fonts/                # Open-license Urdu font (NotoNaskhArabic-Regular.ttf)
│   ├── auth.py               # Password hashing, JWT tokens, role checks
│   ├── create_admin.py       # CLI script to create the first admin
│   ├── database.py           # SQLAlchemy engine and session setup
│   ├── i18n.py               # English, Urdu, and Roman Urdu / Mixed labels
│   ├── main.py               # FastAPI routes and middleware
│   ├── models.py             # ORM models (User, Classroom, Lecture, StudyFile, etc.)
│   ├── notes.py              # Gemini notes, chat, translation, and study pack logic
│   ├── pdf_export.py         # Notebook-style PDF generator
│   ├── storage.py            # Private S3-compatible or local file storage
│   ├── transcription.py      # Gemini and faster-whisper transcription pipeline
│   └── Dockerfile            # Production container with ffmpeg and uvicorn
├── frontend/
│   ├── src/                  # React components (App, Dashboard, LectureView, Settings, etc.)
│   ├── public/               # PWA manifest, service worker, and icons
│   ├── capacitor.config.ts   # Capacitor Android configuration
│   └── vercel.json           # Vercel SPA routing config
├── docs/
│   └── architecture.md       # Mermaid architecture diagram
├── DEPLOY.md                 # Production deployment steps and env vars
├── USER_GUIDE.md             # Teacher and student quick-start guide
├── start.bat                 # Windows launcher for backend and frontend
└── stop.bat                  # Windows script to stop both servers
```

## Local Setup
1. Backend: `cd backend`, create `.venv`, install `requirements-local.txt`, copy `.env.example` to `.env`, run `python -m alembic upgrade head`, and start `uvicorn main:app --reload`.
2. Frontend: `cd frontend`, run `npm install`, and start `npm run dev`.
3. Windows shortcut: double-click `start.bat` (and `stop.bat` to close).

## Environment Variables
`DATABASE_URL`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `GEMINI_MODELS`, `TRANSCRIBER`, `CORS_ORIGINS`, `SITE_URL`, `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `VITE_API_URL`, `VITE_SITE_URL`.

## Deployment
See [DEPLOY.md](DEPLOY.md) for PostgreSQL, private S3 storage, and Vercel/Docker steps.

## Privacy Note
Audio, transcripts, and notes are private to each classroom. Students only see lectures published by their teacher.
