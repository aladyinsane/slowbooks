import { useCallback, useEffect, useState } from "react";
import { StarterRuleBanner } from "./components/StarterRuleBanner";
import { TransactionGrid } from "./components/TransactionGrid";
import { api, type Account, type ImportSummary, type StagedTransaction } from "./lib/api";

/**
 * Import → review → post.
 *
 * The v0.1 slice, and the screen the whole product is about. The design commitment that
 * shapes it is ADR 0006: a category we guessed and a category the user taught us must
 * never look the same, because the dangerous failure is plausible-but-wrong rather than
 * obviously-wrong.
 */
export function App() {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [balanced, setBalanced] = useState<boolean | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [accountId, setAccountId] = useState<number | null>(null);
  const [summary, setSummary] = useState<ImportSummary | null>(null);
  const [rows, setRows] = useState<StagedTransaction[]>([]);
  const [showBanner, setShowBanner] = useState(false);
  const [busy, setBusy] = useState(false);
  const [pendingIds, setPendingIds] = useState<ReadonlySet<number>>(new Set());
  const [posted, setPosted] = useState<string | null>(null);

  const refreshHealth = useCallback(async () => {
    const health = await api.health();
    setBalanced(health.ledger_balanced);
  }, []);

  useEffect(() => {
    Promise.all([api.health(), api.listAccounts()])
      .then(([health, list]) => {
        setBalanced(health.ledger_balanced);
        setAccounts(list);
        const checking = list.find((a) => a.code === "1000");
        if (checking) setAccountId(checking.id);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  async function handleFile(file: File) {
    if (accountId === null) return;
    setBusy(true);
    setError(null);
    setPosted(null);
    try {
      const result = await api.importStatement(accountId, file);
      setSummary(result);
      setRows(await api.listStaged(result.batch_id));
      setShowBanner(result.warn_about_starter_rules);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function categorize(stagedId: number, newAccountId: number) {
    // Optimistic: principle 3 is about the 200th row feeling instant, not the first.
    // Reverted below if the server disagrees.
    const previous = rows;
    setRows((current) =>
      current.map((row) =>
        row.id === stagedId
          ? {
              ...row,
              suggested_account_id: newAccountId,
              // The user just made this call, so it is no longer our guess.
              is_starter_rule: false,
              reason: "you chose this",
            }
          : row,
      ),
    );
    setPendingIds((ids) => new Set(ids).add(stagedId));

    try {
      await api.postStaged(stagedId, newAccountId);
      setRows((current) =>
        current.map((row) =>
          row.id === stagedId ? { ...row, status: "posted" as const } : row,
        ),
      );
      await refreshHealth();
    } catch (err) {
      setRows(previous);
      setError((err as Error).message);
    } finally {
      setPendingIds((ids) => {
        const next = new Set(ids);
        next.delete(stagedId);
        return next;
      });
    }
  }

  async function acceptAll() {
    if (!summary) return;
    setBusy(true);
    try {
      // Acknowledge first: if posting fails the user has still seen the warning, and
      // re-warning them about rules they just accepted would be noise.
      await api.acknowledgeStarterRules();
      const result = await api.postBatch(summary.batch_id);
      setPosted(`Posted ${result.posted}. ${result.still_pending} still need a category.`);
      setRows(await api.listStaged(summary.batch_id));
      setShowBanner(false);
      await refreshHealth();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function reviewInstead() {
    setBusy(true);
    try {
      await api.acknowledgeStarterRules();
      setShowBanner(false);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main>
      <header>
        <h1>SlowBooks</h1>
        <p className="tagline">Simple accounting software that doesn&rsquo;t suck to use.</p>
      </header>

      {error && (
        <div className="status bad-box" role="alert">
          <strong>Something went wrong:</strong> {error}
        </div>
      )}

      <section className="import">
        <label htmlFor="account">Import a statement into</label>
        <select
          id="account"
          value={accountId ?? ""}
          onChange={(event) => setAccountId(Number(event.target.value))}
        >
          {accounts
            .filter((a) => a.type === "asset" || a.type === "liability")
            .map((account) => (
              <option key={account.id} value={account.id}>
                {account.code} {account.name}
              </option>
            ))}
        </select>
        <input
          type="file"
          accept=".csv,text/csv"
          disabled={busy || accountId === null}
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void handleFile(file);
            event.target.value = ""; // let the same file be re-picked after a fix
          }}
        />
      </section>

      {summary && (
        <p className="summary">
          <strong>{summary.filename}</strong>: {summary.rows_read} rows,{" "}
          {summary.auto_categorized} categorized ({summary.from_starter_rules} by starter
          rules), {summary.needs_review} need review
          {summary.duplicates_flagged > 0 &&
            `, ${summary.duplicates_flagged} possible duplicates`}
          .
        </p>
      )}

      {showBanner && summary && (
        <StarterRuleBanner
          count={summary.from_starter_rules}
          onAcceptAll={acceptAll}
          onReview={reviewInstead}
          busy={busy}
        />
      )}

      {posted && <p className="posted">{posted}</p>}

      {rows.length > 0 && (
        <TransactionGrid
          rows={rows}
          accounts={accounts}
          onCategorize={categorize}
          pendingIds={pendingIds}
        />
      )}

      <footer>
        Ledger:{" "}
        <span className={balanced ? "ok" : "bad"}>
          {balanced === null ? "checking…" : balanced ? "balanced" : "OUT OF BALANCE"}
        </span>{" "}
        · {accounts.length} accounts
      </footer>
    </main>
  );
}
