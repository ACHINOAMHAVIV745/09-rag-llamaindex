# TaskFlow - Copilot Instructions

## Project Overview

TaskFlow is a web application for small teams to manage tasks, assign owners and track deadlines.
The UI is multilingual and Hebrew is the primary language, so the interface must fully support RTL.

## Tech Stack

- **Backend**: Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic for migrations
- **Database**: PostgreSQL 16 (see decisions.instructions.md - migrated from SQLite)
- **Frontend**: React 18 + Vite, TypeScript, Tailwind CSS
- **i18n**: react-i18next, translation files under `client/src/locales/<lang>/common.json`
- **Auth**: JWT access tokens (15 min) + refresh tokens (7 days)
- **Testing**: pytest (backend), Vitest + React Testing Library (frontend)

## Project Structure

```
server/
  app/
    api/          # FastAPI routers, one file per resource
    models/       # SQLAlchemy models
    schemas/      # Pydantic request/response schemas
    services/     # business logic, no HTTP code here
    auth/         # JWT creation, validation and middleware
  migrations/     # Alembic migrations
client/
  src/
    components/
    pages/
    locales/      # he, en, ar
    theme/        # colors and design tokens
```

## How to Run

```bash
# backend
cd server
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# frontend
cd client
npm install
npm run dev
```

Required environment variables (in `server/.env`):

- `DATABASE_URL` - PostgreSQL connection string
- `JWT_SECRET` - secret for signing tokens, never commit it
- `JWT_ACCESS_TTL_MINUTES` - default 15
- `UPLOAD_MAX_MB` - max attachment size, default 10
- `CORS_ORIGINS` - comma separated list of allowed origins

## Coding Conventions

- Backend: type hints everywhere, routers stay thin, logic goes in `services/`.
- Every DB schema change must be done through an Alembic migration. Never edit tables manually.
- Frontend: function components and hooks only, no class components.
- All user-facing text goes through i18n keys. No hard-coded strings in components.
- API responses use snake_case; the client converts to camelCase in `client/src/api/http.ts`.

## UI Rules

- **RTL**: Every Hebrew and Arabic screen must render RTL. Use Tailwind logical properties
  (`ms-*`, `me-*`, `ps-*`, `pe-*`, `start-*`, `end-*`) instead of `ml-*`, `mr-*`, `left-*`, `right-*`.
  Code blocks, file paths and API routes shown in the UI stay LTR.
- **Primary color**: Teal `#0F766E` (changed from blue on 2026-11-20, see decisions).
- **Font**: Heebo for Hebrew, Inter for English.
- Attachments larger than 10 MB are rejected on the client before upload.
