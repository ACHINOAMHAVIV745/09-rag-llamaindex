---
applyTo: "**"
---

# Technical Decisions Log

Decisions are listed from oldest to newest. A newer decision overrides an older one on the same topic.

## 2026-09-14 - Backend framework: FastAPI
Chose FastAPI over Flask because of built-in request validation with Pydantic and automatic OpenAPI docs.

## 2026-09-14 - Frontend: React + Vite + TypeScript
Vite was chosen over Create React App because CRA is no longer maintained and Vite builds much faster.

## 2026-09-21 - Database: SQLite (temporary)
Started with SQLite to move fast in the prototype stage.

## 2026-10-05 - Database: migrated to PostgreSQL
**Supersedes the 2026-09-21 decision.** SQLite could not handle concurrent writes from several users.
PostgreSQL 16 is now the only supported database. All data was migrated with a one-time script.

## 2026-10-20 - UI languages: Hebrew and English
The interface will be translated into Hebrew (default) and English.

## 2026-10-22 - RTL approach: `dir` attribute on `<html>`
The `dir` attribute is set on the `<html>` element according to the active language.
Components used `mr-*` / `ml-*` with manual flipping for RTL.

## 2026-11-03 - Primary color: Blue
Primary brand color set to blue `#2563EB`.

## 2026-11-12 - DB change: added `due_date` to `tasks`
Added nullable column `tasks.due_date` (timestamp with time zone). Migration `0007_add_due_date`.

## 2026-11-20 - Primary color changed to Teal
**Supersedes the 2026-11-03 decision.** Blue had poor contrast with the new status badges.
New primary color is teal `#0F766E`. Defined once in `client/src/theme/colors.ts`.

## 2026-11-25 - Arabic added as a third UI language
UI languages are now Hebrew, English and Arabic.

## 2026-11-25 - RTL approach updated: logical properties only
**Supersedes the 2026-10-22 RTL approach.** Manual flipping caused bugs in Arabic screens.
From now on only Tailwind logical properties (`ms-*`, `me-*`, `ps-*`, `pe-*`, `start-*`, `end-*`) are allowed.
The `dir` attribute on `<html>` is still set by language.

## 2026-11-28 - DB change: `priority_label` removed from `tasks`
Removed text column `tasks.priority_label` ("low" / "medium" / "high").
Replaced with integer column `tasks.priority` (1 = low, 2 = medium, 3 = high). Migration `0009_priority_int`.

## 2026-12-01 - DB change: new table `task_comments`
New table `task_comments` with fields: `id`, `task_id` (FK to `tasks`), `author_id` (FK to `users`),
`body`, `created_at`. Migration `0010_task_comments`.

## 2026-12-03 - Attachments stored on disk, not in DB
Attachments are saved under `server/uploads/` and only the path is stored in the DB.
Max size stays 10 MB because of the reverse proxy limit.
