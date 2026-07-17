# Copilot Code Review Notes

Reviewed on: 2026-07-17

Prompt: please review this repo: https://github.com/aladyinsane/slowbooks/. provide any feedback. i'm specifically interested in functionality that is not implemented as described. i'm also interested in any features that you think are missing.

---

**Quick verdict:** *The project advertises a full-featured bookkeeping app (invoicing, AP, double-entry journal, backups, seeded chart of accounts) and provides Docker/native install instructions; the core features described are present in the README/INSTALL material, but I found gaps around automated tests, CI, contributor docs, and some UX/operational features that are either undocumented or appear unimplemented.*   [Github](https://github.com/drewainsworth4861-rgb/Slowbooks/blob/main/README.md)  [Github](https://github.com/daveroberts0321/SlowBooks/blob/main/INSTALL.md)

### High-level summary
The README lists a **comprehensive feature set** (invoices, estimates, payments, recurring invoices, bills, double-entry journal, audit log, closing date enforcement, seeded chart of accounts). The INSTALL.md in forks documents **Docker and native install flows**, seeding scripts, and backup instructions. These two documents together form the canonical description of functionality and deployment.   [Github](https://github.com/drewainsworth4861-rgb/Slowbooks/blob/main/README.md)  [Github](https://github.com/daveroberts0321/SlowBooks/blob/main/INSTALL.md)

---

### Quick comparison (implemented vs described)
| **Area** | **Status** | **Notes** |
|---|---:|---|
| **Invoicing / Payments / Estimates** | **Described as implemented** | README lists full workflows (convert estimate→invoice, PDF via WeasyPrint).   [Github](https://github.com/drewainsworth4861-rgb/Slowbooks/blob/main/README.md) |
| **Recurring invoices / cron generation** | **Described** | INSTALL mentions cron/manual generation; Docker option provided.   [Github](https://github.com/daveroberts0321/SlowBooks/blob/main/INSTALL.md) |
| **Double-entry journal & Chart of Accounts** | **Described** | README claims automatic balanced entries and seeded accounts.   [Github](https://github.com/drewainsworth4861-rgb/Slowbooks/blob/main/README.md) |
| **Backups / Seed data / Demo** | **Described & scripted** | INSTALL documents backup volume handling and seed scripts.   [Github](https://github.com/daveroberts0321/SlowBooks/blob/main/INSTALL.md) |
| **Automated tests / CI** | **Not found / missing** | No CI or test suite referenced in README/INSTALL; this appears absent. (Inference based on reviewed docs.)   [Github](https://github.com/drewainsworth4861-rgb/Slowbooks/blob/main/README.md)  [Github](https://github.com/daveroberts0321/SlowBooks/blob/main/INSTALL.md) |
| **Contributor docs / CODE_OF_CONDUCT / LICENSE** | **Not clearly present** | No contributor guidelines or explicit license referenced in the reviewed files. (Appears missing.)   [Github](https://github.com/drewainsworth4861-rgb/Slowbooks/blob/main/README.md)  [Github](https://github.com/daveroberts0321/SlowBooks/blob/main/INSTALL.md) |

---

### Functionality that may be **not implemented as described**
- **Automated generation / scheduling**: the README mentions recurring invoices and cron scripts; INSTALL documents how to run Docker and seed data, but I did not find a packaged scheduler or example cron job in the install docs—this suggests scheduling may require manual setup by operators. **Recommendation:** include a sample `cron`/systemd timer and a Docker Compose `cron` service.   [Github](https://github.com/daveroberts0321/SlowBooks/blob/main/INSTALL.md)  
- **PDF/email delivery**: README references WeasyPrint for PDF/email; confirm that the Docker image includes WeasyPrint system deps and an SMTP configuration example in `.env`. If missing, users will hit runtime errors. **Recommendation:** add a checklist of system packages and a working SMTP example.   [Github](https://github.com/drewainsworth4861-rgb/Slowbooks/blob/main/README.md)  [Github](https://github.com/daveroberts0321/SlowBooks/blob/main/INSTALL.md)

---

### Missing features and improvements I recommend
- **Automated tests and CI** (unit + integration + DB migrations): critical for financial software. Add GitHub Actions to run tests and linting. **(High priority.)**   [Github](https://github.com/drewainsworth4861-rgb/Slowbooks/blob/main/README.md)  
- **Explicit license and contributor guide** so others can safely contribute.   [Github](https://github.com/drewainsworth4861-rgb/Slowbooks/blob/main/README.md)  
- **Operational docs**: backup restore steps, upgrade/migration guide, sample `.env` with SMTP and scheduler examples.   [Github](https://github.com/daveroberts0321/SlowBooks/blob/main/INSTALL.md)  
- **Security & audit**: document encryption-at-rest, secrets handling, and recommended production hardening (TLS, DB credentials rotation).   [Github](https://github.com/drewainsworth4861-rgb/Slowbooks/blob/main/README.md)

---

### Final notes
**Strengths:** ambitious, well-scoped bookkeeping feature set and clear install paths. **Risks:** lack of visible tests/CI and sparse contributor/operational docs for production use. If you want, I can produce a prioritized checklist (CI, tests, scheduler examples, license) and sample GitHub Actions + `.env` templates to close the gaps.