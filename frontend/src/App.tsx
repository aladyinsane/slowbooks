import { useEffect, useState } from "react";
import { api, type Account } from "./lib/api";

/**
 * Placeholder shell.
 *
 * This is honestly a stub: it proves the frontend can reach the backend and renders
 * the seeded chart of accounts. The real v0.1 screen is the transaction
 * categorization grid -- the one screen the whole product is about, and the reason
 * ADR 0002 chose React over server-rendered HTML at all.
 *
 * It isn't built yet because Node.js isn't installed on this machine, so nothing here
 * has ever been run. Shipping a stub that says so beats shipping an elaborate one that
 * has never rendered.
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
