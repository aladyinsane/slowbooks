import { useEffect, useState } from "react";
import { api, type Account } from "./lib/api";

/**
 * Placeholder shell.
 *
 * Still a stub, but a verified one: it proves the frontend reaches the backend and
 * renders the seeded chart of accounts. Loading it for real is what surfaced the
 * connection-setup race documented in ADR 0002 -- the opening Promise.all below hits
 * a cold backend with two simultaneous requests, which no test was doing.
 *
 * The real v0.1 screen is the transaction categorization grid: the one screen the whole
 * product is about, and the reason ADR 0002 chose React over server-rendered HTML.
 */
export function App() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [balanced, setBalanced] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.health(), api.listAccounts()])
      .then(([health, accts]) => {
        setBalanced(health.ledger_balanced);
        setAccounts(accts);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <main>
      <h1>SlowBooks</h1>
      <p className="tagline">Simple accounting software that doesn&rsquo;t suck to use.</p>

      {error ? (
        <div className="status">
          <p className="bad">Cannot reach the backend: {error}</p>
          <p>
            Start it with <code>uvicorn slowbooks.main:app --reload</code> from{" "}
            <code>backend/</code>.
          </p>
        </div>
      ) : (
        <dl className="status">
          <dt>Ledger</dt>
          <dd className={balanced ? "ok" : "bad"}>
            {balanced === null ? "checking…" : balanced ? "balanced" : "OUT OF BALANCE"}
          </dd>

          <dt>Chart of accounts</dt>
          <dd>{accounts.length} accounts</dd>

          <dt>Next</dt>
          <dd className="muted">Transaction categorization grid — see docs/product/roadmap.md</dd>
        </dl>
      )}
    </main>
  );
}
