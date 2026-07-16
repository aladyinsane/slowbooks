# ADR 0002 — Python + FastAPI backend, React + TypeScript frontend

- **Status:** Accepted
- **Date:** 2026-07-16
- **Decided by:** Lauren (product owner)

## Context

We need a stack for a local-first desktop-ish app (see [ADR 0001](0001-local-first-sqlite.md)).
The dev machine has Python 3.14.6 and **no Node.js installed**.

## Decision

- **Backend:** Python 3.12+ / FastAPI / SQLite via the stdlib `sqlite3` module.
- **Frontend:** React + TypeScript, built with Vite.
- **Boundary:** a JSON HTTP API on localhost.

## Rationale

**Python for the ledger.** The accounting core benefits from Python's `decimal` and
`datetime`, its excellent stdlib `csv` module (bank CSVs are a swamp of encodings and
dialects), and `sqlite3` in the standard library. It's also the language already on the
machine.

**React/TypeScript for the UI.** The central screen is a transaction-categorization grid —
hundreds of rows, keyboard-driven, bulk-select, inline edit, optimistic updates. That is a
genuinely stateful, interaction-dense UI, and it's precisely where a component framework
earns its complexity. TypeScript's type checking is worth having in a money app.

**Why not server-rendered HTMX** (the alternative offered): simpler, no build step, and
would have worked — but the categorization grid with bulk-select and optimistic update is
the one screen where HTMX gets awkward, and it happens to be the screen the entire product
is about. Chose the tool that fits the hardest screen.

## Consequences

**Good**

- Right tool for each half: Python's data handling for the ledger, React's state management
  for the grid.
- FastAPI gives us OpenAPI docs for free, which makes the API self-documenting and gives us
  a path to typed client generation.
- The HTTP boundary keeps ADR 0001's "cloud later is a port, not a rewrite" honest.
- TypeScript catches a real class of bugs at the money/report boundary.

**Bad / accepted costs**

- **Two languages, two toolchains, two dependency trees.** More setup, more CI, more to keep
  current.
- **Node.js is required and not currently installed.** Blocks frontend work until resolved.
  Backend work can proceed independently in the meantime.
- **Two processes to run and eventually to package.** Shipping this as something a
  non-technical owner double-clicks is real work — likely PyInstaller for the backend with
  the built frontend as static assets. Deferred, but not free.
- **JS float risk at the boundary.** Mitigated by ADR 0003: money crosses the API as integer
  minor units and formatted strings, never as a float to be arithmetic'd in JS.

## Follow-ups

- [ ] **Install Node.js LTS** — blocks all frontend work. (Lauren's call; not installing
      system software unprompted.)
- [ ] Decide packaging/distribution story before any public release.
- [ ] Consider generating a typed TS client from the FastAPI OpenAPI schema.
