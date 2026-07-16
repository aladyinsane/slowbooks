import type { Account, StagedTransaction } from "../lib/api";

/**
 * The categorization grid.
 *
 * Every row shows where its category came from (ADR 0006) and why (principle 8). The
 * badge is the load-bearing element: "we guessed" and "you taught us" must never look
 * alike.
 */

interface Props {
  rows: StagedTransaction[];
  accounts: Account[];
  onCategorize: (stagedId: number, accountId: number) => void;
  pendingIds: ReadonlySet<number>;
}

export function TransactionGrid({ rows, accounts, onCategorize, pendingIds }: Props) {
  // Bank accounts are the source of a transaction, never its category -- offering
  // "Business Checking" as a category for a row that came from checking would just be
  // an error the backend rejects. Don't render invalid choices.
  const categories = accounts.filter(
    (account) => account.type !== "asset" || !account.code.startsWith("10"),
  );

  return (
    <table className="grid">
      <thead>
        <tr>
          <th>Date</th>
          <th>Description</th>
          <th className="num">Amount</th>
          <th>Category</th>
          <th>Source</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.id} className={row.status === "duplicate" ? "dupe" : undefined}>
            <td className="date">{row.date}</td>
            <td className="desc" title={row.description}>
              {row.description}
              {row.status === "duplicate" && (
                <span className="badge badge-dupe">possible duplicate</span>
              )}
            </td>
            <td className={row.amount_minor < 0 ? "num out" : "num in"}>{row.amount}</td>
            <td>
              <select
                value={row.suggested_account_id ?? ""}
                disabled={row.status === "posted" || pendingIds.has(row.id)}
                onChange={(event) => onCategorize(row.id, Number(event.target.value))}
              >
                <option value="" disabled>
                  Choose a category…
                </option>
                {categories.map((account) => (
                  <option key={account.id} value={account.id}>
                    {account.code} {account.name}
                  </option>
                ))}
              </select>
            </td>
            <td className="source">
              {row.suggested_account_id === null ? (
                <span className="badge badge-review">needs review</span>
              ) : row.is_starter_rule ? (
                <span className="badge badge-starter" title={row.reason ?? undefined}>
                  starter rule
                </span>
              ) : (
                <span className="badge badge-yours" title={row.reason ?? undefined}>
                  your rule
                </span>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
