# Future Features / Parking Lot

Ideas worth remembering, with the reasoning attached. **Being on this list is not a
commitment.** Principle 4 says every feature must earn its place on the screen — this
document exists so ideas are *remembered* rather than *accreted*, which is precisely the
failure mode we diagnosed in QuickBooks.

Killing something is a valid outcome. Record it here when it happens.

---

## Strong candidates

### Invoicing / Accounts Receivable
Most-requested thing we're not doing. Small businesses need to get paid.
**Why not now:** it's a whole sub-application — templates, delivery, payment links, partial
payments, dunning, aging. Note Xero *cannot track partial payments*, which suggests there's
real room here if we do it well.

### Bills / Accounts Payable
The mirror image. Meaningful for accrual correctness — without A/P, accrual books are
incomplete.

### Statement of Cash Flows
The third big-three statement. Owners often care about it more than the P&L; profitable
businesses die of cash flow. Currently in the v0.4 roadmap.

### Receipt capture + attachments
Attach the receipt image to the transaction. IRS substantiation actually lives here.
OCR is a further step; attachments alone are most of the value and much cheaper.

### Budgeting / forecasting
Budget vs. actual is a natural extension once the P&L exists and is cheap by comparison.

### 1099 contractor tracking
Small, annual, painful, and legally required. Real value density for a small annual event.

### Sales tax
Genuinely hard in the US — thousands of jurisdictions, changing rates, nexus rules. Probably
means integrating a service (Avalara/TaxJar) rather than building it. Depends heavily on
whether our users are product sellers.

---

## Deliberately deferred (with reasons)

### Payroll
**No.** Per-jurisdiction tax tables updating continuously; errors have legal consequences.
This is a company, not a feature. Note that when Intuit ends Desktop support, *payroll tax
tables freeze* — a good illustration of the ongoing obligation you take on.
Better path: integrate with Gusto and import the journal entry.

### Inventory / COGS
FIFO/LIFO/weighted-average is deep, and it touches every report. Xero already does it well.
Only reconsider if our users turn out to be product businesses.

### Multi-currency
FX revaluation touches every report and every balance. Large surface for a US small-business
audience that mostly doesn't need it.

### Bank feeds (Plaid et al.)
Tempting — CSV import is friction. **But:** requires an aggregator (per-connection cost),
credential handling, and a cloud component. That means a subscription and a server, which
undermines ADR 0001's whole position. Direct conflict with the product thesis; would need a
very good answer.

### Multi-entity / consolidation
Those users should buy Xero or QuickBooks. Principle: not for every business.

### Time tracking / project accounting
FreshBooks owns this segment convincingly.

### Mobile app
Real need (photograph a receipt at the restaurant), but conflicts hard with local-first
single-user. Would need the sync layer from ADR 0001's "revisit when."

---

## Speculative

### Accountant collaboration mode
Addresses the strongest counter-argument to the whole product — the CPA is the gatekeeper.
Needs the sync/sharing story we don't have. A read-only exported bundle might capture most
of the value for a fraction of the cost. Worth thinking hard about.

### Local model for rule suggestion
The door left open in [ADR 0005](../decisions/0005-deterministic-rules-categorization.md).
The constraint that keeps it honest: the model proposes a **rule**, never categorizes a
transaction directly. Output stays deterministic, inspectable, editable.

### Sync layer (CRDT or hosted replica)
The unlock for multi-device, collaboration, and mobile — i.e. three of the biggest gaps at
once. Also genuinely hard, and the point where we'd risk becoming what we're competing
against. If we ever do this, "your local file remains authoritative and complete" is the
line we don't cross.

### Open file format / plain-text ledger export
An even stronger anti-lock-in stance: interop with Beancount/ledger-cli. Small audience,
but they're loud and aligned with our values, and it makes the ownership promise concrete
in a way even the SQLite file doesn't.

### Guided period-close checklist
Turn adjusting entries and close into a walkthrough. Very on-brand: taking something
QuickBooks makes obscure and making it a clear sequence of steps.
