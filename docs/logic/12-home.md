# 12. Home page and simpler navigation (phase 1 of the redesign)

Mockups for the full redesign: design canvas "Planner redesign: simpler flow (mockups)". Phase 1 is live; the side menu,
the one-page project view and the simpler Budget page are later phases.

* **Home** (`#home`, the landing page when the address has no tab): "Needs you today" (open To check rows of the loaded
  budget, total owed on invoices, bulk payments larger than the invoices on file, budgets with designs but none built,
  customer invoice drafts), quick actions, one card per project, budgets not linked to a project, money tiles.
  Read-only apart from the quick Add invoice form.
  The "Customers owe us" tile is the same figure as "Clients owe us" on the invoices strip: the sum of what is still
  owing on numbered, non-void client invoices, each from the invoice total `bilTot` (GST rate 0 stays 0) (C13).
* **Gross profit** = sell price − lot − build cost (build = the linked budget total when the project uses its budget, via
  `effP`). Shown on every Home project card and above the results on Inputs. Before financing, fees, tax and overhead.
* **Quick Add invoice**: budget, line, vendor, amount, date, invoice no., type, paid in full (method). Writes the invoice
  (and payment) exactly like the Budget page: `it.invs.push`, optional `it.pays.push` tied to it, `syncAct`, `persist`.
* **Tabs** are grouped: Home | Project: Inputs, Builder + investor, Investor report, Builder report | Costs: Budget,
  To check | Money: Payables, Vendors, Billing. Tabs wrap at every width.
* **Projected final cost** note on Budget: invoiced so far + budget not used yet on lines not marked finished, with
  one-click "mark fully paid lines finished" / "mark all lines with invoices finished". The formula itself is unchanged.

Tests: `tests/home_test.py` (35 checks).

* **Daily inbox check** (bottom of Home): client invoice replies (Need a reply, Disputed, Paid per client, Promised
  payment, No reply in N days), enquiry rows (wrote back / follow-up due), Check now and Check settings (popup in place).
  The morning check result line ("Morning check done ...") shows here too. See [15.5](15-client-invoice-email.md#155-daily-inbox-check-on-home-and-the-settings-popup)
  and [14.7](14-sales-enquiries.md#147-morning-check-morning).
* Add a vendor invoice remembers the last payment method per vendor (see 03.13).
* Add a vendor invoice: changing the Budget keeps what was filled in, including Paid already / Paid by and the Refund /
  credit note box (bug log B13). Amounts use the shared money parser (03 §3.5.1); missing or refused fields are marked red.
