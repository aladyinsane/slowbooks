import { api } from "../lib/api";

/**
 * Getting your books out (ADR 0008).
 *
 * The copy here is doing real work, so it's worth defending. Most software buries
 * export in a settings submenu and words it defensively. Ours says plainly that leaving
 * is easy, because ADR 0001 stakes the whole product on the books being the user's --
 * and a promise you only keep quietly isn't one anybody can rely on.
 *
 * Plain <a download> rather than fetch(): the browser's own download machinery handles
 * the file, no buffering an archive in JS to hand it straight back.
 */
export function ExportPanel() {
  return (
    <section className="export" aria-labelledby="export-heading">
      <h2 id="export-heading">Your books are yours</h2>
      <p className="lede">
        Take them whenever you like. No subscription check, no export limits, and nothing
        here needs SlowBooks to open it.
      </p>

      <dl className="export-options">
        <div>
          <dt>
            <a href={api.exportZipUrl} download>
              Download everything (.zip)
            </a>
          </dt>
          <dd>
            Spreadsheets of every transaction and account, plus a general ledger and trial
            balance your accountant can open. Includes a README explaining every file.
          </dd>
        </div>

        <div>
          <dt>
            <a href={api.exportDatabaseUrl} download>
              Download the book file (.db)
            </a>
          </dt>
          <dd>
            The complete book, exactly as SlowBooks stores it. This is the file to keep as
            a backup — it&rsquo;s the one thing needed to restore everything.
          </dd>
        </div>

        <div>
          <dt>
            <a href={api.exportJsonUrl} download="slowbooks-export.json">
              Download as JSON
            </a>
          </dt>
          <dd>For moving your data into another program.</dd>
        </div>
      </dl>
    </section>
  );
}
