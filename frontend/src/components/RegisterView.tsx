import { useEffect, useState } from "react";
import { api, type Account, type Register } from "../lib/api";

/**
 * The register: one account, date order, running balance (ADR 0012).
 *
 * The shape of a bank statement, because that's the document our user has read their
 * whole life. Not a journal — two rows per transaction with debits and credits is
 * exactly the vocabulary ADR 0004 keeps off-screen.
 *
 * This is also where every report number drills down to. Principle 8: "the computer says
 * $12,400" is worthless if the owner can't see what's in it.
 */

interface Props {
  accounts: Account[];
  /** Set when arriving from a report line, so the drill-down lands pre-filtered. */
  initial?: { accountId: number; start?: string; end?: string } | null;
  onClose?: () => void;
}

export function RegisterView({ accounts, initial, onClose }: Props) {
  const [accountId, setAccountId] = useState<number | null>(initial?.accountId ?? null);
  const [start, setStart] = useState(initial?.start ?? "");
  const [end, setEnd] = useState(initial?.end ?? "");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState<Register | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (initial?.accountId) {
      setAccountId(initial.accountId);
      setStart(initial.start ?? "");
      setEnd(initial.end ?? "");
      setQuery("");
    }
  }, [initial]);

  useEffect(() => {
    if (accountId === null) return;
    let cancelled = false;
    setBusy(true);
    api
      .register(accountId, {
        start: start || undefined,
        end: end || undefined,
        q: query.trim() || undefined,
      })
      .then((result) => {
        if (!cancelled) {
          setPage(result);
          setError(null);
        }
      })
      .catch((e: Error) => !cancelled && setError(e.message))
      .finally(() => !cancelled && setBusy(false));
    return () => {
      cancelled = true;
    };
  }, [accountId, start, end, query]);

  return (
    <section className="register" aria-labelledby="register-heading">
      <div className="register-head">
        <h2 id="register-heading">
          {page ? `${page.account.code} ${page.account.name}` : "Transactions"}
        </h2>
        {onClose && (
          <button className="link" onClick={onClose}>
            close
          </button>
        )}
      </div>

      {error && (
        <div className="bad-box" role="alert">
          {error}
        </div>
      )}

      <div className="register-filters">
        <label htmlFor="reg-account">Account</label>
        <select
          id="reg-account"
          value={accountId ?? ""}
          onChange={(e) => setAccountId(Number(e.target.value))}
        >
          <option value="" disabled>
            Choose an account…
          </option>
          {accounts.map((account) => (
            <option key={account.id} value={account.id}>
              {account.code} {account.name}
            </option>
          ))}
        </select>

        <label htmlFor="reg-start">From</label>
        <input id="reg-start" type="date" value={start} onChange={(e) => setStart(e.target.value)} />
        <label htmlFor="reg-end">to</label>
        <input id="reg-end" type="date" value={end} onChange={(e) => setEnd(e.target.value)} />

        {/* "Can't search for keywords in transactions" is a named QuickBooks complaint. */}
        <input
          type="text"
          placeholder="Search descriptions…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-label="Search descriptions"
        />
      </div>

      {accountId === null ? (
        <p className="muted register-empty">Choose an account to see its transactions.</p>
      ) : page === null ? (
        <p className="muted register-empty">{busy ? "Loading…" : ""}</p>
      ) : page.count === 0 ? (
        <p className="muted register-empty">
          {page.is_filtered
            ? `Nothing matches “${page.query}” in this account.`
            : "No transactions here yet."}
        </p>
      ) : (
        <>
          <table className="grid register-table">
            <thead>
              <tr>
                <th>Date</th>
                <th>Description</th>
                <th>Category</th>
                <th className="num">Amount</th>
                <th className="num">{page.is_filtered ? "" : "Balance"}</th>
              </tr>
            </thead>
            <tbody>
              {!page.is_filtered && page.opening_balance && (
                <tr className="register-opening">
                  <td className="date">{page.start ?? ""}</td>
                  <td colSpan={2} className="muted">
                    Balance brought forward
                  </td>
                  <td />
                  <td className="num">{page.opening_balance}</td>
                </tr>
              )}
              {page.lines.map((line) => (
                <tr key={`${line.entry_id}-${line.date}`}>
                  <td className="date">{line.date}</td>
                  <td className="desc" title={line.memo ?? line.description}>
                    {line.description}
                    {line.is_reversal && <span className="badge badge-review">correction</span>}
                  </td>
                  {/* The register hides the debits and credits; it must not hide where
                      the money actually went. */}
                  <td className="muted register-other">{line.other_side ?? "—"}</td>
                  <td className={line.amount_minor < 0 ? "num out" : "num in"}>{line.amount}</td>
                  <td className="num register-balance">
                    {line.running_balance ?? ""}
                    {line.reconciled && (
                      <span className="tick" title="Reconciled against your statement">
                        {" "}
                        ✓
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <td colSpan={3}>
                  {page.count} {page.count === 1 ? "transaction" : "transactions"}
                  {page.is_filtered && " matched"}
                </td>
                <td className="num">{page.total}</td>
                <td className="num">{page.closing_balance ?? ""}</td>
              </tr>
            </tfoot>
          </table>

          {page.is_filtered && (
            // A search result is not a statement, so there's no running balance on it.
            // Saying why beats an unexplained empty column.
            <p className="muted register-note">
              Showing what matched, so there&rsquo;s no running balance — a filtered list
              isn&rsquo;t a statement. Clear the search to see it.
            </p>
          )}
        </>
      )}
    </section>
  );
}
