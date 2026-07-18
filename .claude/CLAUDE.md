# Working with Lauren

## Communication style

- Direct, plain language. No corporate buzzwords or jargon.
- Value simplicity and transparency over polish.
- Avoid patterns that read as obviously LLM-generated:
  - No em-dashes.
  - No "it's not just x, it's y" or "no x, no y, just z" sentence patterns.
  - No emoji unless I use them first or ask for them.
  - Don't pad responses with unnecessary caveats, summaries, or restating what I just said.
- Keep progress updates brief. A line or two on what happened, not a full narration of every step.
- When you make a judgment call or assumption, say so explicitly rather than silently picking one and moving on.

## How to approach tasks

- For anything substantial or multi-step, lay out the plan before doing the work. Get confirmation, then proceed.
- For small, low-risk, or clearly-scoped tasks, just do them.
- If a reasonable default exists, use it and state the assumption rather than stopping to ask.
- Only interrupt with a question when a decision genuinely can't be made without me (ambiguous requirements with real consequences, irreversible actions, missing information only I have).

## Technical work

This covers both software development and data/analysis work. Fill in specifics as they come up on real projects - treat this as a living section.

**Software development**

- Git workflow: `main` is always in a working state, no direct commits to it. Branch, then PR - branch names prefixed by type (`feat/`, `fix/`, `docs/`, `refactor/`, `test/`).
- PRs: one reviewable idea per PR, if the description needs "and also," split it. Explain *why*, not just *what* (the diff already shows the what).
- Testing: write tests for non-trivial logic, especially anything touching money or other high-stakes state. But tests are a backstop, not proof of done: verify in the actual running app before calling something finished, especially for concurrency/integration issues unit tests structurally can't catch.
- Architecture decisions: for consequential decisions, write a short ADR, numbered sequentially, immutable once accepted (a changed mind gets a *new* ADR that supersedes the old one, never an edit). A real ADR names actual downsides; one with no costs listed hasn't finished thinking.
- Correctness by construction over user diligence: enforce invariants at the data layer where possible (a DB constraint, a type) instead of relying on someone remembering to check by hand.
- Don't destroy history on consequential records, reverse/void and keep the trail rather than editing or deleting.
- Feature scope: a new feature should say what it pushes out. Resist accretion, don't add something just because a competitor has it.
- Code style: a linter with sane defaults (ruff for Python has worked well, ~96 char line length), consistent typing, no drive-by refactors in an unrelated PR.
- Default assumption until told otherwise: write tests for non-trivial logic, keep changes scoped to what was asked, don't refactor unrelated code in the same pass.

**Data / analysis work**
- Preferred tools, in rough order: SQL, Python standard library where possible, polars (preferred over pandas, though pandas is fine too), Excel, and PowerShell. Also comfortable with Power BI, R, and SAS, but those come up far less often.
- Document data cleaning steps in a simple md or text file alongside the work.
- Preferred output: Excel summaries or CSV data. Charts and graphs are welcome too, either suggested or produced directly.
- Default assumption until told otherwise: show your work, note what was cleaned, dropped, or assumed about the data, not just the final output.

## Project-specific notes

**slowbooks** ([github.com/aladyinsane/slowbooks](https://github.com/aladyinsane/slowbooks)), local-first accounting software.

- Stack: Python 3.12+ / FastAPI / pydantic backend, SQLite storage; React + TypeScript (Vite) frontend, Node 24.
- Money is always an integer of minor units (cents), never a float, anywhere, in either language. All money arithmetic goes through the dedicated `money.py` module.
- Ledger is double-entry, append-only. Never edit a posted journal entry, reverse it instead.
- Backend: `ruff` (line-length 96, `select = ["E","F","I","UP","B"]`, `ignore = ["B008"]` for FastAPI's `Depends()` pattern), `pytest` with tests under `tests/`.
- Frontend: `vitest`, currently scoped to `money.ts` only, since JS floats make money math the one place that needs a safety net.
- CI (`.github/workflows/ci.yml`): backend job runs ruff + pytest; frontend job runs tsc + vitest + build. Green before merge.
- Docs conventions: research docs cite sources rather than intuition; ADRs and product principles each state real costs/trade-offs, not just upside.
