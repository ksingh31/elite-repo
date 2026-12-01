# Logic specification (per section)

Precise enough to re-implement the app. Read with [../data-model.md](../data-model.md) and
[../architecture.md](../architecture.md).

| # | Doc | Covers |
|---|---|---|
| 1 | [01-calc-engine.md](01-calc-engine.md) | `calc()`: GST, net sell, realtor, tax, overhead, costs, the five financing options (A Lender, A Lender + Private draws, Private draws, Cash + Private draws, All cash), short private loans, peak cash, ROI / annualized, investor and company split, low–high ranges |
| 2 | [02-pages-and-reports.md](02-pages-and-reports.md) | Inputs page and sidebar, mobile mini summary, Builder + investor, Investor report, Builder report, PDF generator, projects |
| 3 | [03-budget.md](03-budget.md) | budFigs (estimate / invoiced / projected / finished / contingency), build cost sources and project link, Budget page, versions and compare, invoices & payments, move entries, Manage item types (instant save + reopen) |
| 4 | [04-upgrades.md](04-upgrades.md) | upgrades data and rules, UI, backup sub-rows |
| 5 | [05-to-check.md](05-to-check.md) | To check: source, classification, matching, actions, ops, stage/save/reopen/discard, K:L writes |
| 6 | [06-save-drafts-undo.md](06-save-drafts-undo.md) | device drafts, stale drafts, diff / notice bar, guards, Save for team, restore + undo, checkbox rule |
| 7 | [07-backups-sheets.md](07-backups-sheets.md) | buildBackup / buildSheets, per-budget sheet layout (Summary, Budget with upgrade sub-rows, type tabs), safe swap, restore points, sync check, daily backup, server guard |
| 8 | [08-ui.md](08-ui.md) | visual system, standing UI rules, layouts, windows, QA sweep |
| 9 | [09-payables.md](09-payables.md) | Payables: who we owe across projects, record / split payments, apply lump payments, CSV, company payments (`coPays`) |
| 10 | [10-vendors.md](10-vendors.md) | Vendors: directory built from invoices, vendor card, details, clean-up groups, merge / rename, hooks |
| 11 | [11-billing.md](11-billing.md) | Billing: customer invoices, never-repeating numbers, issue, PDF, send / resend / reminder / receipt, payments, void and fix a mistake |
| 12 | [12-home.md](12-home.md) | Home page, gross profit, quick Add invoice, Daily inbox check card |
| 13 | [13-find-and-history.md](13-find-and-history.md) | Find panel, in-app Back / Forward |
| 14 | [14-sales-enquiries.md](14-sales-enquiries.md) | Sales view: Typeform import via Zapier, statuses, follow-ups, Gmail send, Assigned to, AI email writer, Enquiries backup sheet, morning check |
| 15 | [15-client-invoice-email.md](15-client-invoice-email.md) | Client invoices: autosave, Drive backup, Gmail send, Resend / Send reminder / Mark as sent, invoice reply check, inbox check settings |
| 16 | [16-gmail-enquiries.md](16-gmail-enquiries.md) | Gmail enquiries: source tabs, sync (incremental, daily), duplicates and To check, reply in the same thread, bulk email source, backup tab |

Also: Job budget grouped table, search and paid receipt in 03 (3.11 to 3.13); dropdowns and payment badges in 08;
the single unsaved-changes list in 06 (6.8).
