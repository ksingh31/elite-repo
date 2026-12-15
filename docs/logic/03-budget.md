# 3. Budget page, budget figures, invoices and payments, move entries, item types

## 3.1 Model recap
`store.budgets[] → versions[] (oldest first; last = current, editable; older = locked) → items[]`. Each item:
`amt` base budget, `act` invoiced, `invs[]`, `pays[]`, optional `ups[]` (upgrades, [04-upgrades.md](04-upgrades.md)),
optional `done` (finished). See [../data-model.md](../data-model.md).

Helpers: `upYes(i)` = Σ amt of upgrades with `yes`; `lineTot(i) = amt + upYes(i)`; `vTotal(v) = Σ lineTot`;
`paid(i) = Σ pays.amt`; `syncAct(it)`: when a line has invoices, `act = round2(Σ invs.amt)` (lines without invoices keep a typed `act`).

## 3.2 Budget figures — `budFigs(v, cont)`
```
for each item i:  a = lineTot(i); x = +i.act
  est += a; inv += x
  if x > a + 0.005: over += x − a; overN++
  if i.done: proj += x                       // finished lines use what was invoiced
  else:      proj += max(a, x); left += max(0, a − x)
contingency = left * cont
return {est, inv, proj: proj + contingency, left, over, overN, cont: contingency}
```
* **Budget estimate** = `est`, **Invoiced so far** = `inv`, **Projected final cost** = `proj` (+ contingency),
  **Finished** lines: projected uses invoiced; **Over budget** = lines invoiced above their line total.

## 3.3 Build cost sources (project ↔ budget link)
`project.budget = {use, id, ver:'latest'|versionId, src, manual, cont}`. `resolveBudget(p)` → `{bud, v, total, figs, src, latest}`
or `{missing:true}` when the budget was deleted:
| `src` | label (`SRCNAME`) | total |
|---|---|---|
| `proj` (default for new links) | Projected | `figs.proj` (incl. contingency `cont`) |
| `budget` (default when absent) | Budget estimate | `figs.est` |
| `inv` | Invoiced so far | `figs.inv` |
| `manual` | Entered by hand | `+manual` if a number, else `figs.proj` |

`effP(p)` = `{...p, build: total}` whenever linked (the typed `p.build` is kept underneath). Linking from the Budget page
(`b-link`) sets `{use:true, id, ver:'latest', src:'proj'}`; unlinking (`b-unlink`) or deleting the budget copies the current
total into `p.build` (rounded to cents) so the project's numbers don't jump. The Inputs build field shows the source radio
group, version picker (latest or pinned), contingency %, manual amount, an "Open budget" link and a warning when the
estimate is below what is already invoiced ("Consider Projected").

The backup's `buildBackup.resolve` repeats this logic (upgrades included) for the Projects tab.

**Pinned version (B6, `btPinItems`).** A project pinned to an older version ("vN · date (stays)") keeps that version's
budget amounts (and Yes upgrades), but its invoiced amounts and Finished ticks come from the latest version: each pinned
line is matched to a latest line by id, else by category + name (as Compare does); latest lines with invoices that the
pinned version doesn't have count with no budget. So "Invoiced so far" = the latest version's invoices, and "Expected
final cost" = per line max(pinned budget, latest invoiced) (invoiced when finished). Budget only = the pinned amounts, as
before. Latest / build options are unchanged. The backup's own `resolve` does the same (inline, self-contained).

## 3.4 Budget page (`#v-budget`, `renderBudget`)
* **Toolbar** (`#budbar`): budget picker `#bsel`, Rename budget, New budget (from template `BTEMPLATE`: 7 categories,
  52 items, amounts blank), Duplicate (new budget with a copy of the latest version), Delete budget (typed confirm; linked
  projects switch to a typed build cost), Open Google Sheet (`#bsheet`, when `sheetId`), Backups.
* **Version row**: version picker (`b-view`), Compare with (`bcmp`; previous version by default, or none), New version
  (modal `#vmodal`: label `vN`, date, "What changed" note, copy from any version → becomes latest, projects on "latest"
  follow it), Delete version (latest only, typed confirm; projects pinned to it go back to latest), Link project select +
  button (same height as the select), Manage item types.
* **Tiles**: Budget total (vN) (with "base + upgrades" sub line), Change from <compare>, Invoiced so far, Paid so far,
  Still owed on invoices, Projected final cost, Per sq ft above grade = `(total − base*rate)/above`, Per sq ft all floors =
  `total/(above+base)` (version fields `above` sq ft, `base` basement sq ft, `rate` basement $/sq ft, default 120).
* **Upgrades summary card** (when any) and **To check banner** (when the sheet has open rows).
* **Table** grouped by category (collapsible `b-toggle`): Item (item-type select limited to unused names of that
  category + "New item type…"), Budget (money input), [Upgrades chip / Line total when "Show upgrades"], Invoiced (button →
  Invoices & payments window, shows count; typed when no invoices), Over/under (`act − lineTot`, with %), Paid / owed
  (`Paid in full` / `$x owed` / `$x overpaid`), Finished checkbox (compact, only the box clickable, hint "finished lines use
  the invoiced amount in Projected"), Notes, delete. Changed rows (vs saved) get a marker. Compare mode shows the other
  version's values and up/down arrows. Category subtotal rows. Add item per category (`b-additem` picks the first unused
  type or opens the new-type input), Add category (`#bnewcat`).
* Older versions are read only (no inputs).
* Table fits at ~1300 px with upgrades + invoices shown (columns reflow; Notes not cut off). Phones: rows become cards.

## 3.5 Invoices & payments window (`#pmodal`, `renderPay`)
Per line: header totals (invoiced, paid, owed), "By type" chips (Trade / Material / Service / Other), invoice cards
(vendor with autocomplete from all vendors, invoice no., date, type, amount, note; paid status `PAID` / `$x DUE`),
per-invoice **Pay** (pre-selects the invoice; the amount box is filled with what is left on it, selected so typing
replaces it; `data-auto` marks it as filled in, so it doesn't count as "typed"), payments list
(date, method from `METHODS`, amount, reference, linked invoice or "not tied to an invoice"), add invoice / add payment
forms, inline edit with **Cancel** (snapshot on entering edit `pEditStart`, restore on Cancel/Esc `pEditCancel`), delete
invoice (typed confirm; its payments become unlinked), **Move** buttons. Any change runs `syncAct`. Closing with typed but
not added values asks (`requestClose`).

### 3.5.1 Money boxes (bug log batch "money", module `fixmoney`)
* **One parser** `moneyParse(x)` → `{ok, v, empty}` (next to `numIn`, which now returns `moneyParse(x).v`). Accepts digits,
  one dot, proper thousands commas (`1,234.50`), `$`, spaces and a leading minus (also `−`). Refuses everything else
  (`1500,50`, `1.5k`, `2.000,00`, `12abc`, `(100)`, `1e5`, `1,23`): `ok:false, v:0`. Rounded to cents (`10.555` → 10.56).
* Used by every money box: budget line amount / invoiced, upgrade price, design line amounts and prices, + Add invoice,
  + Add payment, Paid receipt, inline Edit invoice / payment, the old typed "invoiced", Home "Add a vendor invoice".
  A refused amount is **not saved**: amber warning ("… isn’t an amount. Use numbers only, with a dot for cents, e.g.
  1500.50."), the box is marked red (`aria-invalid`) with the same short note under it (`small.fm-x`). Inline edits:
  **Done** waits while a box is red. Edit invoice / payment also refuse 0 and a blank vendor (same checks as Add).
  Budget lines stay 0 or more; invoices, payments and upgrades may be negative.
* At or above **$250,000** (`FM_BIG`) for one line, invoice, payment or upgrade: "Is $X right?" first (Yes adds it,
  Cancel leaves the old value). Unchanged values don't ask.
* **Refund / credit note** box (`#hm-refund` on Home's quick add): ticked, the amount is saved negative (same as typing
  a minus). In the Invoices and payments window the boxes `#pn-refund` / `#in-refund` were replaced by the redesign
  (§3.5.2): the **Money in / out** choice and the New invoice **Invoice / Credit note** choice save the same data.
* **+ Add payment** pre-selects the oldest invoice with money owing (`wmoney`), and the amount follows the chosen invoice
  until the user types their own figure. No separate "Pay remaining" button.
* Error messages (`Enter…`, `Type…`, `Pick…`, `Choose…`, `… is already in …`) show as amber warnings; on phones the
  message box moves above the on-screen keyboard (`visualViewport`).
* Deleting asks with a plain Delete / Cancel (`confirmBox(..., plain)`) and offers **Undo** right after (§3.15); the typed
  "delete" is asked only for a **large delete** (§3.15: a budget or project, $25,000 or more, more than 5 entries).
* Phones (≤ 640 px): the window sits on the bottom of the screen and is never taller than the visible screen
  (`100dvh` / `--fm-vvh` = visual viewport height), so Close is never under the browser bar.
* Enter / Go in the payment amount or reference adds the payment; in New category adds the category. Budget boxes are
  read as "Budget amount" / "Invoiced amount" by screen readers. Payment methods default to Cheque everywhere when this
  device has no memory for the vendor (Paid receipt and Paid in full used Visa).

### 3.5.2 Line window redesign: activity, Money in / out, refunds (redesign batch "refund", module `refund`)
Display and entry only: every sum is the same as before (`it.act` = invoices via `syncAct`, Paid = `paid(it)` = sum of
payments, Owed = max(0, act − paid), Overpaid = max(0, paid − act)).
* **Line header (R1).** Under the name a status pill: `Owe $X` (act > paid), `Overpaid $X`, `Credit $X` (overpaid and
  kept as credit), `Paid`, or `Nothing invoiced yet`. Phones (≤ 640 px): **Budget · Invoiced · Paid** in 3 columns
  (Budget = `lineTot(it)`), the big tiles and bar are hidden; wider screens keep the tiles.
* **Activity list (R2).** Default on phones; "By invoice" (the old cards with filters, badges key and Not linked group)
  one tap away and the default above 640 px. One row per invoice (INV), payment (PAY), refund = minus payment (REF),
  credit note = minus invoice (CR) and expected refund (dashed REF), newest first (expected refunds on top, undated
  last; same day: payments before invoices). Row: tag, vendor (a payment's vendor = its invoice's vendor, else
  `p.vendor`, else the vendor of the payment it refunds), short detail (invoice no. / date / method / reference / what
  it is for / owed), amount (refunds and credit notes with a minus, purple). Tap a row for + Pay, Paid in full, Refund on
  this…, Refund received… (credit note), Link to invoice, Edit (the old inline form, with Delete), Move…, Vendor page.
  Latest 6 rows + **Show N more**; more than 8 rows adds a search box. A Find jump or a new receipt opens its row.
* **Money in / out (R3)** (`+ Money in / out`, was + Add payment): a radiogroup of 3 buttons.
  - *We paid* = the old payment form (For invoice, Amount, Date, Method, Reference), saved by `addPay` unchanged.
  - *Refund back* = a minus payment, method `Refund / credit`. "For which payment" (optional): a payment of the line
    (`forPay` = its id; `inv` = that payment's invoice) or a credit note (`inv` = the credit note, which then shows
    Settled / Part refunded as before). A refund on no invoice keeps the typed vendor in `p.vendor`.
  - *Credit note* = a minus invoice (vendor required, credit note no., date, type = the linked invoice's, note =
    "What it is for"); "For which invoice" (optional) → `forInv`.
  Amounts are typed positive (a minus, 0 or junk is refused with a note under the box); ≥ $250,000 asks "Is $X right?".
  A refund larger than what was paid to that vendor on the line (net of refunds, plus payments with no vendor name)
  asks "More than was paid?" first. Refund back has **All overpaid $X** (when the line is overpaid) and **Part of it**
  (puts the cursor in the amount). A live line **After this: (Invoiced) · Paid · Owed · Overpaid** uses `paid()` and
  `syncAct()` on a copy. Typed vendor / credit note no. count for the "Discard what you typed?" question; a redraw keeps
  the choice and what the user changed. The New invoice form keeps all its fields (Vendor, Invoice no., Date, Type,
  Amount, Paid now); its Refund tick became **Invoice / Credit note** (credit note = minus invoice, as before).
* **Refund expected (R4).** Refund back with **Money already received** unticked makes no payment. It adds
  `it.expRefunds[] = {id, amt (positive), vendor, date, forPay?, inv?, ref?}` (no sum reads it). The list shows
  "Refund expected $X" with **Mark received** (asks the date, then adds the normal minus payment with that date,
  method `Refund / credit`, same links, and removes the note) and **Remove** (plain Delete / Cancel).
* **Overpaid line (R5).** Paid > invoiced: "You paid $X more than the invoices" with **Vendor refunds it** (Money in /
  out on Refund back with All overpaid filled) and **Keep as credit** (`it.keepCredit = {amt, date}`: the prompt hides
  and the pill says Credit $X; Undo keep as credit removes it). The flag is cleared when the line is no longer
  overpaid after `syncAct` (a new invoice used it up), a refund or a received expected refund. Expected refunds that
  cover the overpayment replace the prompt by "Refund expected $X".
* **Data:** additive only (`forPay`, `forInv`, `expRefunds`, `keepCredit`); old data loads unchanged and opening the
  window changes nothing. Team saves and the co-editing merge carry them like any line field (arrays by `id`).
  **Backup sheets do not carry them** (the Payments tab columns are unchanged; an expected refund is not money yet).
  "See what changed" lists "refund of $X from V expected", "expected refund … marked received / removed",
  "overpaid $X kept as credit" / "no longer kept as credit".
* **The 6 cases**, tested end to end in `tests/redesign_refund_test.py` (line, category and budget totals, reload, team
  save, two people at once):
  1. *Part payment*: We paid, invoice picked, type part of the amount → Paid goes up by it, the line still owes the rest.
  2. *Full refund*: Vendor refunds it → All overpaid → Save refund: a minus payment; the line is Paid, not overpaid.
  3. *Partial refund*: Refund on this… (the payment row) → Part of it → e.g. $600 of $1,000 overpaid: still $400 overpaid.
  4. *Credit note on one invoice*: Credit note, For which invoice → minus invoice; Invoiced and Owed go down.
  5. *Credit kept for the next invoice*: Keep as credit → pill Credit $X; the next invoice uses it up (flag cleared).
  6. *Refund promised, not received*: untick Money already received → noted only (Paid unchanged); Mark received later
     adds the minus payment with the day it came.

## 3.6 Move entries (`moveEntry(o)`, `#mvmodal`)
Moves an **invoice** (with its linked payments), a **single payment**, or a **whole line** (to another category and/or item
type), latest version only. `o.dry:true` computes on a clone for the live preview.
* Invoice: removed from F with its payments, pushed to T; `F.act = Σ F.invs`, `T.act = Σ T.invs`. Warning when T had a typed
  invoiced amount and no invoices (it switches to invoice-based).
* Payment: moved to T, linked to `toInvId` or unlinked; warning if it was tied to an invoice that stays.
* Line: `cat`/`name` change; refuses duplicates in the target category; adds the category to `v.cats`.
* Preview lines: each line "invoiced a → b · paid a → b · owed/overpaid", invoice paid status before/after, category
  subtotals, and **Projected final cost before → after** (`budFigs(V,0).proj`). Result `{ok, kind, title, summary, lines, warn,
  from, to, projBefore, projAfter, applied}`. The window has search (`#mv-q`), the current line disabled, Confirm disabled
  until a target is picked, Cancel.

## 3.7 Item types (Manage item types, `#tmodal`)
Edits `store.catalog` (categories and names). Shows usage counts (`typeUse`, `catUse`); used types can't be deleted;
rename renames matching budget lines in every budget; delete asks for a typed confirmation. **Saves to the team instantly**
(`saveTypes`): it applies the same mutation to a fresh copy of the saved store (`PRISTINE`) and publishes only that, so other
unsaved changes stay unsaved on the device (the device draft is re-based on the new `savedAt`). The window **stays open**:
before publishing it writes `sessionStorage['ec-types-reopen']` (scroll, focus target, half-typed names, message, savedAt);
if the host reloads the page, `tReopen()` (on load, < 2 min old) reopens the window, restores scroll/focus/typed text and
shows "Saved for the team". Failure keeps the change as an unsaved change. Without team save it stays on the device.
**Standard vs one-off types (R29)**: each type has a "New budgets" box (only the box is clickable, 44 px). Ticked = a
standard type: every new budget (`blankVersion`) starts with a $0 line of it. Unticked = a one-off: it stays in the
dropdowns everywhere but new budgets don't start with it, and building from a build option adds it only if this budget
already uses it. Stored additively as `catalog[i].once = [names]` (missing = every type is standard, so old data behaves
as before); rename and delete keep the list in step. A category whose every type is a one-off is not added to new
budgets either.

## 3.8 Inline edit rules
Money inputs show thousands separators and are never truncated; numbers parse by stripping `$ , % spaces`. Budget cell
edits use `data-b="item:<id>:<field>"` → `setB()`; version fields `v:<field>`. Every edit is an unsaved change.

## 3.9 Designs (`b.designs`, `b.built`, `project.budget.design`)
Designs are the different homes that could be built (e.g. Bungalow, 2 storey front garage), compared **before**
building. Versions (3.4) stay exactly as before: revisions over time of the budget that is being built. All fields are
additive and optional; a budget without `designs` looks and works as before.

* `budget.designs[] = {id, name, note, above, base, rate, sell?, cats[], items[{id, cat, name, amt, note, ups?}]}`;
  `budget.built` = id of the design the budget was made from.
* **Designs card** (`dCard`, above Versions; entry point "+ Compare designs" in the Versions header when there are none):
  one card per design (total, lowest, per sq ft above grade, selling price − budget, Edit, Build this design / Switch to
  this), "+ Add design" (start from current budget, a copy of a design, or the empty template), editor (`dEditor`: fields
  + lines by category, add/remove line, Delete design, Done; `data-d` inputs → `dSet`), and the **Compare designs** table
  (`dCmp`: category totals, tap to show lines, "Lines that differ"/"All lines", Total with lowest, per sq ft, selling
  price, selling price − budget). Open by default until a design is built, then folds to "Building: <name>".
* **Build this design** (`dBuild`, asks first via `askQ`): when the budget has one empty version (no amounts, invoices,
  payments, upgrades, finished), the design's lines replace it; otherwise a new version vN+1 is made from the design and
  invoices, payments, upgrades, finished ticks and typed actuals of the latest version are **copied** to matching lines
  (cat + name; missing lines added at $0). The previous version is unchanged. `built` is set, projects' `design` picks
  are cleared (they follow the latest version as usual).
* **Projects before building**: the Version dropdown (Inputs and Used by) has a "Designs (before building)" group;
  `project.budget.design` makes `resolveBudget` (and the backup's resolve) use that design's lines. Ignored once built.
* **Compare with** defaults to No comparison; lines are matched by id, else by category + name.
* **Actual invoiced** cell: a button (`b-payinv`) that opens the Invoices & payments window with the invoice form; amounts
  are no longer typed in the table.
* Upgrades stay on each version's lines ("Upgrades in vN"); building a design copies the design lines' upgrades.
* Design `lot?` (lot price): cards, editor and compare show **Gross return** = selling price − lot − budget (falls back
  to "Selling price − budget" when no design has a lot price).
* The Designs card stays open after building (built design outlined, "Switch to this" on the others); the editor opens
  under all cards. While no design is built and the budget is empty (`dEmpty`), the Versions/tiles/Items cards are hidden
  behind a "No design is built yet" note. Building adds every catalog item type missing from the design at $0. Version
  cards show "Design: <name>" for versions made from a design. Discard resets the Designs card state.
* Compare designs shows all lines of an opened category (differing lines bold); the checkbox "Show only lines that
  differ" (`#bddiff`) filters. Columns have fixed widths. App title: "Project planner & budget tracker".

## 3.10 Budget page usability (Nov 28)
* Tiles sit at the top of the page (hidden while `dEmpty`). "Still owed" and the new "Projected vs budget" tile use a
  warning colour when above 0; Still owed notes payments not tied to an invoice. Projected final cost stays the last tile.
* Items: filter chips All / Over budget / Still owed / Not finished (`bflt`; subtotals and Total always cover every line);
  "Open/Close all categories" (`b-catall`, remembered per device in `localStorage ec-cats`); categories start closed on
  widths ≤ 768 unless that preference says open.
* Invoices & payments window: search (vendor / invoice no.) and "Unpaid only" when a line has more than 5 invoices; the
  title row with Close stays visible while scrolling. Enter adds the invoice / creates the version / adds the design.
* Amounts and sq ft reject letters and negatives and are rounded to cents; version names cannot be blank or duplicated.
* After an edit re-render, focus moves to the next control instead of being lost.
* `guard()` treats the app as clean when the store equals the last team save (e.g. a value typed back).
* Duplicate budget copies budget lines and upgrades only (no invoices, payments, actuals or Finished ticks).
* **Budget, version and category actions (bug-fix batch budact, Dec 2026)**:
  * New budget / Duplicate budget run straight away when there are unsaved changes (the changes stay unsaved); only text
    typed but not added still asks "Discard what you typed?" first (B1). Both ask for the budget's name in the shared
    question window (`bNameAsk`, prefilled with a free name such as "New budget 2" / "X (copy)"); a name another budget
    already has (any case) is refused with a message and the window stays open. Rename budget refuses a used name too (U8).
  * Duplicate budget gives every copied line a new id (B17). Versions keep their line ids on purpose (compare, client
    invoices for upgrades and invoice carry-over match lines by id).
  * "Edited" markers are keyed by budget + version + line (`diffStores` adds `budgetId|versionId|lineId` keys next to the
    plain line ids), so a change shows only on the line that changed, not on copies in another budget or version (B17).
  * New version: the suggested name is the first unused `vN`; a used name is refused (B18). Copying amounts from an
    **older** version takes budget amounts (and its upgrades) from that version, but invoices, payments, typed spent
    amounts and Finished ticks from the current (latest) lines (`bvCarry`): matched by line id, else category + name;
    a current line with money that the older version lacks is added at a $0 budget; upgrades the older version lacks
    are kept. The window shows a note with the counts (`#vm-carry`) (B3).
  * Delete version: its invoices, payments and Finished ticks move to the matching lines of the previous version (same
    rule; lines missing there are added at $0). The typed confirm states the counts and where they go (B4).
  * Adding a new category that is not yet in the shared list asks first ("… for all budgets?": every new budget starts
    with it). A new item type asks **Only this budget** (a one-off, `catalog.once`, see 3.7) or **Every new budget** (a
    standard type) (R29).
  * **Rename category** (under each category of the editable version, beside "+ Add item", R29): asks for the new name
    (a name already used by another category is refused) and renames it on every line, version category list and
    build option line of every budget, in the shared list and in the fold state. An unsaved change: the note has Undo
    (puts the old name back on exactly those entries), Discard undoes it, Save for team shares it; other people's
    unsaved changes are merged field by field by sync when they reload (tested with 2 and 3 people). An empty category in the editable version has "Remove empty category"; if it was
    added since the last team save and nothing else uses it, it also leaves the shared list (B11).
  * "Mark all N lines with invoices finished" asks first, listing the lines (invoiced of budget) and the projected final
    cost before → after (U7). "Mark the fully paid lines finished" is unchanged.


**Wording:** designs are called **Build options** everywhere in the UI (data keys stay `designs` / `design`; the backup sheet tab stays `Designs`). In Inputs, a project linked to a budget with build options and none built shows a **Pick a build option** block (one button per option with its total, plus None); it sets `project.budget.design` through the same path as the Version select. The Budget dropdown shows “N build options from $X” instead of $0 for such a budget.

### Build options: current wording and flow (Nov 2026)

On screen "design" reads **build option** (rename at build time; code names keep `design`/`d*`).

* Each option card: **Edit** (hidden on all cards once one is being built), **Build this option**, or on others
  **Switch to this option**. The built card shows "You are building X…" with **Go to budget lines** and **Stop building**.
* **Stop building** (`fxUnbuild`, asks first): removes the version made from the option (or zeroes v1 if it replaced the
  empty one) and clears `built`. Blocked with a dialog when invoices, payments, finished ticks or budget-added upgrades
  exist on the lines. Upgrades that came from the option itself do not block (they stay on the option).
* After building, the Items filter resets so all lines show.
* **Upgrades on option lines** (fixup module): the option editor has Upgrades and Line total columns using the same
  upgrade chip and panel as the budget. Option totals, compare and Home count upgrades set to Yes (`lineTot`).
  Building copies them (new ids); switching keeps the option's upgrades and adds ones carried from the budget, without
  doubles (same name and amount). "See what changed" lists upgrade changes on option lines.

## 3.11 Job budget grouped table (`gtab`, Nov 2026)
Display only: the table from `renderBudget()` is kept (every `data-b`, `data-done`, `data-act`, `data-id`, `tr.bitem`,
`tr.cat`, `tr.tot`, `td.c-*` stays) and decorated after each render, so handlers, saving, filters, compare and the To
check flag work unchanged. No figure is worked out differently: each one is the cell's own text or the same sums
`renderBudget` uses (`amt`, `act`, `paid()`, `lineTot()`, `upYes()`).
* **Columns**: Item · Plan · Invoices · Done · Payments · Status · Actions, top-aligned, with a header band and 3 px
  separators between categories. The Item column wraps the name (label over the item select), the note shows under the
  name ("+ note" opens the note input), the Done tick sits before the name, and a status chip is drawn from data
  attributes. Rows become cards when the columns would not fit at their minimum (Item 170 px, money columns sized for
  7-digit figures); under 1000 px the rows are a little tighter.
* **Category rows** use the page fold style (chevron, title, muted summary with done counts) and show the category
  totals on the name line.
* **Upgrade beside the input**: "+ Upgrade" sits on the same line as the budget input with the Line total right-aligned
  in the Plan panel. Tried in order, the same for every line: button beside the input; compact button (icon over a short
  label, still 44 px); (rows only) Line total drops under the button; else the older layout (button on its own line).
  Only positions are measured.
* **Budget figure shown once**: category and total rows show the total (budget + upgrades set to Yes) with
  "Budget $X" under it. When the two are the same only the total shows; when they differ the sub-line reads
  "Budget $X · +$Y upgrades" and the row's own Upgrades cell is hidden (it would say the same again).
* **Filters** All lines / Over budget / Still owed / Not finished (`bflt`, unchanged rules; subtotals and Total always
  cover every line).
* **Fold state per filter**: "All lines" keeps the existing state (`bopen` + the saved Open all / Close all choice).
  Each other filter keeps its own state while switching filters (`gtFO[bflt] = {all, cats}`; starts open so a filter
  shows its matching lines; Open all / Close all and category clicks change only that filter). Before, any filter forced
  every category open and hid Open all / Close all.
  The per-filter state lives in memory for the open page only.
* **Phones** (redesign "mobud", approved mockups Main / Lines, Dec 14; table class `mb` when the cards are under
  520 px wide and Compare is off; Compare and tablets / desktop keep the layouts above). Layout only, no data change:
  * Top of Items: 4 tiles in 2 x 2 — Budget (version), Invoiced with "$X over / under (Y%)" against the budget,
    Paid, Still owed (+ "overpaid, not taken off" when any). Same totals as the page tiles (`vTotal`, invoiced,
    `paid()`, `btOwed`).
  * Category chips All / Over budget / Still owed with counts (category invoiced > its total; category owed > $0.50).
    They only hide categories on this screen (`mbF`, memory only, starts on All, never saved). The line filters stay.
  * Legend once above the list (Paid / Owed / Budget left / Over). Each category is one card (the same fold button):
    name + item count, pill Over $X / Under $X / On budget / Not invoiced yet, one bar against max(budget, invoiced)
    (paid up to the invoices, owed, budget left grey or over red), one wrapping line "Budget · Invoiced · Paid ·
    Owed $X (· overpaid $Y)" or "Paid in full". Tapping opens / closes it as before.
  * Opened category: Budget / Invoiced / Paid / Owed in 4 columns (2 x 2 when a figure would not fit), the pill, and a
    note naming lines paid more than invoiced. Each line is a two-row button: name + "Owe $X" / "Overpaid $X" / "Paid",
    then "Budget $X · Invoiced $Y · $Z over/under" (+ "✓ Finished"). Tapping it opens the line's full card (item type,
    note, budget box on its own row, upgrades, invoices and payments boxes full width, finished, move, remove); open
    lines are kept in memory (`mbX`) across re-renders. A line added with "+ Add item", or shown by Find, opens.
    Every way to a line opens it (and its category) on phones: the invoices and payments window for a line
    (`openPay`: line buttons, Find invoice / payment results, Payables / Vendors / Home "Open in budget", a window
    reopened after a sync), and any focus or scroll sent to an element of a folded line (focus back from a window,
    upgrades refocus, Find's flash). The To check flag and the Edited / Kept in view tags stay on the short row.
  * Category and Total cards: owed and overpaid each on their own line in the Paid box (no lone "·").
  * An opened category reads as one outlined section (owner feedback): the header card and every row of the
    category (short lines, an opened line, its upgrades panel, + Add item and the category's other buttons) share one
    outer border and radius; rows inside are separated by thin inset dividers (no per-line card outline or gap); an
    opened line sits nested in a subtle inner panel. gtab.js marks the rows `mb-in` / `mb-last` after each render and
    when a line opens. Closed categories stay compact cards. Opening slides the rows in (0.18 s) and turns the chevron;
    an opened line's card fades in; no animation with prefers-reduced-motion.
  * Figures in every card wrap inside it (amount never split); note box 16 px (no iPhone zoom); no text inflation.
* Tests (build workspace): `gtab_test.py`; phones: `redesign_mobud_test.py`.

## 3.12 Budget search (`bsearch`)
A search box in the Items toolbar beside the filters. Filters the grouped table live, **inside** the selected filter.
* Matches (case-insensitive, extra spaces ignored): category name (then all its lines show), item name, line note,
  budget amount, upgrades (name, note, requested by, amount), invoices (vendor, invoice no., note, date, amount) and
  payments (reference / cheque no., method, note, date, amount, payee = the vendor of the paid invoice). A number like
  "245" or "245.10" finds those amounts.
* Matches are highlighted and a "Matches:" hint says what was found. When the hint is about an invoice or payment it is
  a button: it opens the line's invoices and payments window and marks the first matching invoice / payment with the
  search mark (`hlMark`, see 13.1): the Activity row on phones, the By invoice card on wide screens, whichever shows (a
  payment past "Show N more" opens the whole list) (R35). Esc, the × button or "Clear search" clears it;
  "/" jumps to the box; focus and caret stay while typing.
* Categories with matches are shown open while searching, in a fold state of its own: `gtCatOpen` / `gtCatSet` and
  `bopen` are not touched, so the saved open / closed state (All lines and each filter) comes back when the search is
  cleared.
* Go to the box (UI1): Enter / Down goes to the next match, Shift+Enter / Up to the previous one ("3 of 7" bar,
  Next / Previous, see 13.1 "Going through the matches"). Matches in table order: a category name → the category row;
  item name, note or an upgrade → the line row; the budget figure → the line's Budget amount box; each matching
  invoice / payment → the invoices and payments window opens on that line with it marked (Activity row on phones, card
  on wide screens). The category opens (search fold state) and on phones the folded line opens.
* Recent searches (UI1): under the empty box while it has focus, the last 5 (this device only).
* Nothing found (UI14): "No lines match “roofng”. Did you mean Roofing?" (button runs it; offered only when it finds
  lines; "… in all lines" when only the filter hides them) plus what to try; under a filter also **Search all lines**
  (clears the filter, keeps the search). A filter with no lines and no search says why ("No line is over budget right
  now.", "Nothing is still owed on any line.", "Every line is marked finished.", "Every line has a budget amount.") with
  **Show all lines**. Phones: the category chips that leave nothing get **Show all categories**. The invoices and
  payments window search's "Nothing matches" / "No invoices match" gets "Did you mean …?" and **Clear search**.
* Display only: category and total rows keep their real totals; no data or saving changes.
* Tests (build workspace): `bsearch_test.py`, `ui_uisearch_test.py`.

## 3.13 Paid receipt and Paid in full (`paynow`)
A receipt paid on the spot (hardware store, card at the counter) is entered in one step.
* Invoices & payments window: **+ Paid receipt** next to + Add invoice, and a **Paid now** box in the New invoice form.
  Ticked, "Add invoice and payment" adds the invoice (same shape as `addInv`) and a payment linked to it (same shape as
  `addPay`, `inv` = the invoice id, same amount) with one `persist()`, so it is one change: Discard and the window's
  Discard undo both together.
* **Paid in full** on an unpaid invoice card asks first (amount, method, date), then adds the payment for what is left.
* The last method used per vendor is kept on this device only (`localStorage ec-paynow`) and prefills the method. A
  vendor last paid on the spot gets Paid now ticked, with a note saying why. Home "Add a vendor invoice" uses the same
  memory for "Paid already?" and "Paid by".
* Change list: the two lines become one ("Line: added <vendor> invoice #123 $245.10, paid by Visa"; a payment that pays
  off an invoice reads "... marked paid in full ($245.10, Visa)").
* No new data fields; amounts and sums are unchanged. Payment badges in this window: [08-ui.md](08-ui.md#payment-badges).
* Tests (build workspace): `paynow_test.py`.

## 3.14 Budget table fixes (bug log batch "budtab", module `budtab`)
* **Still owed (B8).** "Still owed on invoices", the category and Total rows' Paid cells and the grouped table's category
  summary add up what is owed line by line (`btOwed`: each line's invoiced − paid when above 0), so a deposit or an
  overpayment on one line no longer cancels what is owed on another. Money paid ahead on other lines is shown apart
  (tile note "Not taken off: $X paid ahead or overpaid on other lines"; rows "$X owed · $Y overpaid"). This now agrees with
  the Still owed filter. Bills to pay keeps its own total (all invoices − all payments).
* **Compare (B9).** Lines that are only in the compared version get a row "Removed in vN" (struck-through name, compared
  amount, change −$X "removed"); category change and subtotal of the compared version include them. A category that only
  the compared version has gets its header row (no Add item there). Not shown while a filter or search is on.
* **Upgrades (B16, U12).** A status other than Approved turns Yes off; Yes makes the status Approved. Prices keep their
  sign everywhere (`btPl`: "−$500.00", never "+-$500.00"). With Show upgrades off the budget box stays; under it
  "+$X upgrades · total $Y".
* **No budget yet (U13).** A line whose budget is 0 shows an empty box ("No budget"); a 0 typed on purpose is kept as 0 and
  marked with the optional line field `zero:true` (removed when another amount, or nothing, is typed). Totals read the
  amount as before (empty = 0). Filter chip **No budget yet** (`bflt='nob'`) lists lines with 0 and no `zero` mark; the
  filter row also shows when there are no invoices yet.
* **Kept in view (U9).** A line added or edited while a filter or the table search is on stays on screen with a "Kept in
  view" tag, until a filter chip or the search text is changed (that starts a clean list).
* **Undo (U5).** Removing an upgrade (×) or deleting a line shows a message with **Undo** (12 s): it puts back just that
  line's upgrades, or the deleted line at its place, as an unsaved change (`persistClean`). Other actions keep "Discard".
* **Move line (B19).** The preview's category subtotals and moved amount use line totals (Yes upgrades included).
* **Back / Forward / Find (B12).** With typed text on the page (new category, new item type, build option name) or in an
  open window, the "Discard what you typed?" question comes BEFORE the budget or project changes; Go back leaves
  everything on the current budget. Applies to the app's Back / Forward, Find jumps and every `hmGo` link.
* Tests: `tests/fix_budtab_test.py`.

## 3.15 Undo, keyboard entry, line history, empty states (UI batch "uiedit": UI6 UI10 UI13 UI14, module `uiedit`)
* **Undo for every delete and bulk change (UI6).** The message after the change carries **Undo** (the budtab message:
  about 10 s, paused while the pointer is on it or a button in it has focus). Covered: invoices, payments, expected
  refunds, credit notes, lines and upgrades (budtab's own Undo), versions, budgets, projects, categories, build options,
  vendor records and vendor merges / renames / "different vendors", company payments, client invoice drafts and payments,
  "Mark the N fully paid lines finished", "Mark all N lines with invoices finished", Bills to pay "one payment for several
  invoices" and "apply unmatched payments". How: `ueRun(fn)` keeps a copy of each top-level part of the data before the
  change and, after it, the list of differences (`syDiff`, by id; a removed entry remembers the ids before it). Undo puts
  back only those differences (`ueApplyBack`), newest first; a place someone changed since keeps its new value and the
  message says "Undone, except N changes made since then, which were kept". Undo is an ordinary edit: it marks the page
  unsaved (or clean again when it brings back the team copy exactly, `persistClean`), goes into the device draft and is
  shared with Save for team; after a team save, Undo + Save for team brings the entry back for everyone (by id, so the
  co-edit merge treats it like any added entry). Manage item types saves for the team at once, so its deletes keep the
  typed confirmation and have no Undo.
* **Large delete = typed "delete"** (`ueBig`, `UE_BIG` = $25,000, `UE_MANY` = 5): a whole budget or project; an invoice or
  payment of $25,000 or more; a line whose line total, invoiced or paid is $25,000 or more, or that has more than 5
  invoices and payments together; a version whose lines differ from the version before it by $25,000 or more in total, or
  in more than 5 lines (added, removed, renamed, moved or a different amount). Anything else: plain Delete / Cancel. The
  question says "You can undo it right after." or "This is a large delete, so type delete to confirm."
* **Keyboard flow (UI10).** New invoice: Tab goes Vendor → Invoice no. → Amount → Date (the Amount box sits before Date),
  then Type. **Enter** in Vendor, Invoice no., Amount or Date (or the Paid now reference) adds the invoice and opens a new
  empty New invoice with the cursor in Vendor ("Added. Type the next one, or press Escape to stop."); Escape in that empty
  form closes it. Money in / out: Enter in Vendor, Credit note no., Amount, Date or Reference saves and opens a new empty
  form in the same mode (We paid: cursor in For invoice; Refund back / Credit note: in Vendor; Tab goes Vendor → Credit
  note no. → Amount → Date). A refused amount or a "Is $X right?" question keeps the form as typed; after Yes the new row
  opens. Budget line: Enter in a line's budget amount saves it and adds a new line in the same category under it (as
  "+ Add item to …") with the cursor on its item; a refused amount adds nothing. Clicking the buttons works as before.
* **Line history (UI13).** `item.amtLog` (optional, additive) = the last 20 changes of the line's budget amount:
  `{id, at (ISO time), who, from, to}`; `who` = the name picked under Sales "Who are you?" on this browser, else
  "Someone". Recorded when the amount box is changed (`setB`); changes by the same person on this page before the next
  team save are one entry (from the first to the last amount; removed when it ends where it started). Nothing adds it up;
  it is saved with the team data, copied with a new version (and kept by Undo). Each line has a **History** link (with the
  number of changes) beside "+ note"; on phones inside the opened line. The window lists who, from, to and when, newest
  first. Several people: entries have ids, so the merge keeps both people's entries (first entries on both sides: the
  list merge `syListMerge`; later ones: added by id). No sync.js change was needed.
* **Empty states (UI14).** Budget with no lines: a note above the table (why, and "+ Add item to …" / New category).
  Category with no lines: a row "No lines in X yet. Click + Add item to X …, or remove the empty category". Trades and
  suppliers with no vendor at all: "No vendors yet" (the list builds itself from invoices; + Add vendor) and Open Job
  budget. Bills to pay with no supplier invoice at all: "No supplier invoices yet" (where to add them) and Open Job budget.
  A line with no invoices and Client invoices with none already explain what to do. Search / filter empty states: batch
  uisearch.
* Tests: `tests/ui_uiedit_test.py`.
