---
applyTo: "**"
---

# Warnings and Sensitive Areas

Read this before changing any of the areas below.

## Auth middleware - severity: HIGH
File: `server/app/auth/middleware.py`
Do not change the JWT validation hook without running the full auth test suite (`pytest tests/auth`).
A previous change (2026-10-30) accidentally accepted expired tokens for 2 days.
Marked as do-not-touch on 2026-10-31.

## Applied migrations - severity: HIGH
Folder: `server/migrations/versions/`
Never edit a migration that was already applied. Always create a new migration instead.
Editing `0009_priority_int` would break every environment that already ran it.
Marked on 2026-11-28.

## `JWT_SECRET` - severity: HIGH
Never log it, never commit it, never print it in error messages.

## Translation keys - severity: MEDIUM
Folder: `client/src/locales/`
Do not rename existing keys. Arabic and Hebrew translators work from the key list,
and a renamed key silently falls back to English. Marked on 2026-11-25.

## Theme colors - severity: MEDIUM
File: `client/src/theme/colors.ts`
The primary color must be changed only here. Hard-coded hex values in components are not allowed.
Marked on 2026-11-20.

## Upload size limit - severity: MEDIUM
The 10 MB attachment limit is enforced in three places: the client, the FastAPI endpoint and the reverse proxy.
Changing it in one place only causes confusing errors. All three must change together.
Marked on 2026-12-03.

## `task_comments` deletion - severity: LOW
Comments are deleted with `ON DELETE CASCADE` when a task is deleted. Do not add soft delete
to tasks without handling comments too. Marked on 2026-12-01.
