# 13. Find panel and in-app Back / Forward

Module `find` (bottom-left dock, device-only state, nothing saved).

## 13.1 Find
Collapsed: a **Find** pill. Open (click, or Ctrl/Cmd+K; Esc closes): a small panel that stays open on desktop while
the user clicks through matches; on phones it closes when a match is opened.

- **Index** (built from the open store on each search): budget lines, invoices, payments (latest version of every
  budget), vendors, projects, budgets, customer invoices (Billing).
- **Typing** filters on the device (`fdParse`): type words (invoice / payment / vendor), status words (paid / unpaid /
  owing / partly), an amount written with `$`, `,` or `.`, and the remaining words, which must all appear in the row's
  text (vendor, invoice no., line, budget, linked project names, date).
- **Ask** (Enter): only when the `sample` capability is granted. Sends the question plus project, budget and vendor
  **names** (no rows, no amounts) to the quick model tier and expects one small JSON filter (`type, status, vendor,
  project, budget, min, max, amt, from, to, words, say`). `fdClean` whitelists every field; the answer is never used
  as markup. If the filter finds nothing but the typed words do, the typed words win. Without the capability the
  Ask button is hidden and typing still works.
- **Result list**: type chip, title, line · budget · date · paid state, amount; first 12, "Show all N". One kind of
  money row only → shows the total.
- **Open a match**: project → Inputs with that project; budget → Budget; vendor → its vendor card; customer invoice
  → Billing detail; invoice / payment / line → Budget of that line with the line's invoices window open (search box
  pre-filled with the invoice number or vendor).

## 13.2 Back / Forward
Two round buttons beside Find. The page keeps its own list (max 60) of places: tab hash + current project + current
budget, recorded after clicks, select changes and hash changes. Back / Forward call `hmGo(hash, budget, project)`.
If the unsaved-changes question stops the move, the position is restored. Not available while a window is open.
The tab is also in the URL hash and project/budget in `?p=&b=`, so the browser's own buttons work when the page is
opened directly; inside Claude's viewer the browser buttons belong to the outer page, hence the in-app buttons.
