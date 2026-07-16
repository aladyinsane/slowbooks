# Development Workflow

## Branch → PR → review

`main` is always working. No direct commits to `main`.

```bash
git checkout main && git pull
git checkout -b feat/short-description
# ... work, committing as you go ...
git push -u origin feat/short-description
gh pr create --fill
```

Branch naming:

| Prefix | For |
|---|---|
| `feat/` | new capability |
| `fix/` | bug fix |
| `docs/` | documentation only |
| `refactor/` | no behavior change |
| `test/` | tests only |

## PR expectations

- One reviewable idea per PR. If the description needs "and also," split it.
- Say **why**, not just what. The what is in the diff.
- New decisions of consequence get an ADR in `docs/decisions/`.
- Anything touching money gets tests.

## ADRs

When a decision would make a future reader ask "why on earth is it like this," write it
down. Copy the format of an existing one in `docs/decisions/`. Numbered sequentially,
immutable once accepted — superseded by a *new* ADR that references the old one, never
edited into a lie. (Same principle as the ledger, for the same reason.)

The **Consequences** section must contain real costs. An ADR with no downsides listed hasn't
finished thinking.

## The rules that don't bend

1. **No `float` anywhere near money.** Integer minor units, always
   ([ADR 0003](../decisions/0003-money-as-integer-minor-units.md)).
2. **All money arithmetic goes through `money.py`.**
3. **Only `ledger.py` writes journal entries.**
4. **Never edit a posted journal entry.** Reverse it
   ([ADR 0004](../decisions/0004-double-entry-immutable-ledger.md)).
5. **Never break the accounting identity.** The tests will catch you; the reviewer should
   catch you first.

## Setup

**Backend** (works today):

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -e ".[dev]"
pytest                         # verify
uvicorn slowbooks.main:app --reload
```

**Frontend** (needs Node.js LTS — **not currently installed on this machine**):

```bash
cd frontend
npm install
npm run dev
```
