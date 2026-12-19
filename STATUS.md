Tier: Parked
On resume: pick a CPA and send `docs/review/cpa-review-request.md`.

# Status

## Waiting on Lauren

## In progress

## Ready

- Upgrade frontend vite 5 to 8 and vitest 2 to 5 to clear 3 critical dev-tool advisories (vite, vitest, tinypool). Left out of the security PR #25 on 2026-12-18 because they are major upgrades. None of them ships in the built app.

## Done

- 2026-12-19: Security PR #25 merged: `npm audit fix` cleared the 3 high advisories in frontend. The 3 criticals are in Ready.
