import type { Account, StagedTransaction } from "../lib/api";

/**
 * The categorization grid.
 *
 * Two commitments are visible here:
 *
 * - ADR 0006: every row shows where its category came from and why. "We guessed" and
 *   "you taught us" must never look alike.
 * - ADR 0007: a transfer is not a category. Transfer rows don't get a category dropdown
 *   at all, because there is no correct answer to put in it.
 */

interface Props {
  rows: StagedTransaction[];
  accounts: Account[];
  onCategorize: (stagedId: number, accountId: number) => void;
  onUnlinkTransfer: (stagedId: number) => void;
  pendingIds: ReadonlySet<number>;
}

export function TransactionGrid({
  rows,
  accounts,
  onCategorize,
  onUnlinkTransfer,
  pendingIds,
}: Props) {
  // Categories are what money is spent on or earned from. Statement accounts are where
  // money *lives* -- they're transfer targets, listed separately, never as a category.
  const categories = accounts.filter((a) => !a.is_statement_account);
  const statementAccounts = accounts.filter((a) => a.is_statement_account);

  // Money cannot be transferred into the account it is already in. Offering the row's
  // own account would be offering an option that can only ever error.
  const transferTargetsFor = (row: StagedTransaction) =>
    statementAccounts.filter((a) => a.id !== row.account_id);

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
        {rows.map((row) => {
          const locked = row.status === "posted" || pendingIds.has(row.id);
          return (
            <tr
              key={row.id}
              className={
                row.status === "duplicate" ? "dupe" : row.is_transfer ? "transfer" : undefined
              }
            >
              <td className="date">{row.date}</td>
              <td className="desc" title={row.description}>
                {row.description}
                {row.status === "duplicate" && (
                  <span className="badge badge-dupe">possible duplicate</span>
                )}
              </td>
              <td className={row.amount_minor < 0 ? "num out" : "num in"}>{row.amount}</td>

              <td>
                {row.is_transfer ? (
                  // No dropdown: money moving between your own accounts has no category,
                  // and offering one would be offering a wrong answer.
                  <span className="transfer-cell">
                    {row.amount_minor < 0 ? "Transfer to " : "Transfer from "}
                    <strong>{row.transfer_counterpart?.account ?? "another account"}</strong>
                    <span className="note"> · not income or expense</span>
                  </span>
                ) : (
                  <select
                    value={row.suggested_account_id ?? ""}
                    disabled={locked}
                    onChange={(event) => onCategorize(row.id, Number(event.target.value))}
                  >
                    <option value="" disabled>
                      Choose a category…
                    </option>
                    <optgroup label="Categories">
                      {categories.map((account) => (
                        <option key={account.id} value={account.id}>
                          {account.code} {account.name}
                        </option>
                      ))}
                    </optgroup>
                    {/* The option that used to be missing entirely -- the reason a
                        transfer could only be recorded wrongly (ADR 0007). */}
                    <optgroup label="Transfer to another account">
                      {transferTargetsFor(row).map((account) => (
                        <option key={account.id} value={account.id}>
                          {account.code} {account.name}
                        </option>
                      ))}
                    </optgroup>
                  </select>
                )}
              </td>

              <td className="source">
                {row.is_transfer ? (
                  <>
                    <span
                      className="badge badge-transfer"
                      title={
                        row.transfer_counterpart
                          ? `Matched to ${row.transfer_counterpart.description} on ${row.transfer_counterpart.date}`
                          : undefined
                      }
                    >
                      transfer
                    </span>
                    {!locked && (
                      // Detection is a suggestion, never a verdict: two unrelated $500
                      // movements in a week look identical to a transfer (ADR 0007).
                      <button
                        className="link"
                        onClick={() => onUnlinkTransfer(row.id)}
                        title="These are two separate transactions, not a transfer"
                      >
                        not a transfer
                      </button>
                    )}
                  </>
                ) : row.suggested_account_id === null ? (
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
          );
        })}
      </tbody>
    </table>
  );
}
