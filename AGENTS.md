# AGENTS.md

## Stack & Architecture
- **Backend**: FastAPI first, Python 3.14.
- **Database**: SQLite now, PostgreSQL later.
- **Frontend**: React later.

## Core Data Rules
- Notes must use **ONLY** the teacher's transcript.
- **Never** modify or overwrite original audio or transcript files/records.
- Supported languages: English (`en`), Urdu (`ur`), Roman Urdu (`ur-Latn`), mixed (`ur-en`).

## Workflow & Security
- Store all secrets in `.env` (never commit `.env`).
- Do **not** run package installs; provide the install command to the user.
- Test every feature with real data, not only mocks.
- Keep replies under 10 lines.
