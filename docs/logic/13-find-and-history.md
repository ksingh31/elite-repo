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
- **Result list** (UI1): grouped by type with a heading and count (Projects, Budgets, Vendors, Customer invoices,
  Invoices, Payments, Budget lines; a group whose name starts with the typed words comes first), each row: type chip,
  title, line · budget · date · paid state, amount, the typed words in bold (`strong.fd-w`). Up to 5 per group (12 when
  there is one group), "Show all N". One kind of money row only → shows the total. A line found only by its amount
  is marked on its Budget amount box (`amt:`).
- **Empty box**: the hint plus the last 5 searches ("Recent searches", Clear recent searches).
- **No match** (UI14): "No matches for “roofng”. Did you mean Roofing?" (button runs the suggestion) and what to try.
  Suggestions (`dymFind`): each typed word not found is compared with the words of the names (edit distance 1 up to 4
  letters, 2 up to 8, 3 above, a longer word's same-length start counts too); offered only if it finds something.
- **Open a match** (`fdGo`): first every popup still open (from the last jump or anything else) is closed with
  its normal close (`requestClose`), so unsaved changes still ask Save / Discard / Go back; while that question shows,
  the jump stops. Then: project → Inputs with that project; budget → Budget; vendor → its vendor card (header
  highlighted); customer invoice → Billing detail; **line** → its row in the Job budget table: the line filter
  (Over budget / Still owed / Not finished) and the table search are cleared and its category is opened, then the
  row is scrolled to the middle of the screen and highlighted; **invoice / payment** → the line's invoices window,
  no search filter, scrolled to that invoice card or payment row and highlighted.
- **Highlight / search mark** (`hlMark(el,id,sel)` / `hlClear()` / `hlId()` in module find, also on `window`; class
  `.hl-mark`: clear yellow fill + outline, dark yellow fill with light text in dark mode) (R35). One at a time. The
  marked id (`line:<item>`, `inv:<invoice>`, `pay:<payment>` or a selector) is stored, and after every redraw the mark
  is put back on the new element with that id (a MutationObserver while a mark is on), without scrolling again. It
  stays after clicks elsewhere and redraws; it goes on the next jump or search (typing in Find or the budget search),
  Esc, and when the invoices window that holds it closes. On phones a marked line is opened (gtab's scrollIntoView
  hook). Ids added for UI1: `amt:<item>` (the line's Budget amount cell), `cat:<category>` (the category row).
  Display only.
- **Going through the matches** (UI1, `SX` in module find; one list at a time, from Find or from the budget search):
  - Enter in the search box goes to the first match; Enter / Down = next, Shift+Enter / Up = previous, in the search
    box and on the marked box; wraps round. In Find, Enter asks (the Ask model) only when nothing matches here.
  - Each step: closes windows as a jump does, opens what is needed (category, the folded line on phones, the
    invoices and payments window), marks the exact box, scrolls it to the middle, **moves focus to it** (tabindex -1
    if needed; after a redraw focus goes to the new box if nothing else took it) and announces "Match 3 of 7, Framing
    amount" (aria-live `#sx-live`). Clicking a Find result is the same step.
  - A bar (`#sx-bar`, fixed bottom right; on phones full width above the bottom buttons, icon-only buttons, hidden
    while Find is open) shows "3 of 7", the match name, Previous, Next and × (removes the mark). The Find box also
    says "Match 3 of 7" and outlines the current result.
    While the bar shows (`html.sx-on`, `--sxpad` = its top to the bottom of the screen + 12 px) the page and any open
    window (`.mbox`) get that much room at the bottom, so everything can be scrolled clear of it, and the marked
    box has a matching scroll-margin-bottom, so it is centred above the bar (a box taller than that keeps its top on
    screen).
  - On phones the marked line card is filled with the mark colour too (its ::after card layer), light and dark.
  - The list ends on a new search, Esc, × or leaving Job budget (budget search list).
- **Shortcuts**: "/" or Ctrl/Cmd+F puts the cursor in search: the budget search on Job budget, else Find. Ctrl+F in
  the budget search opens Find with the same words; in a window with its own search (invoices and payments) it goes
  there. Never while typing in a field (the key types as usual), and Ctrl+F in the Find box or a window without a
  search is left to the browser. Ctrl/Cmd+K still opens Find. Esc in Find clears its search and the mark and closes it.
- **Recent searches**: the last 5 searches (newest first, no repeats) are kept when a match is opened or the box is
  left with matches; stored only on this device (`localStorage` key `ec-recent-search`), never in the team data.
  Shown in Find when its box is empty and under the empty budget search box (Down moves into the list).

## 13.2 Back / Forward
Two round buttons beside Find. The page keeps its own list (max 60) of places: tab hash + current project + current
budget, recorded after clicks, select changes and hash changes. Back / Forward call `hmGo(hash, budget, project)`.
If the unsaved-changes question stops the move, the position is restored. Not available while a window is open.
The tab is also in the URL hash and project/budget in `?p=&b=`, so the browser's own buttons work when the page is
opened directly; inside Claude's viewer the browser buttons belong to the outer page, hence the in-app buttons.

## 13.3 Header (module `hdr`)
At start-up the existing header nodes are rearranged once (ids, `data-act`s and listeners unchanged; if it fails the
old header stays):

- **Top bar**: Back / Forward, app name, Find (opens the Find panel under the bar; icon only under 980 px), save state
  pill, Backups, Save for team, More (⋯).
- **More menu**: Export, Import, Light / Dark. Closes on Esc (focus back to ⋯), outside click, or after Export / Import.
- **Sections**: Home, Project, Costs, Money. A section link goes to the page last opened in that section (first page
  by default). The pages of the open section are the original `.tabs` links; links of other sections get `hidden`,
  and the row is hidden when the section has one page (Home). The To check count is mirrored as a badge on Costs.
- Project / budget / "Whole company" bars sit below, on the light row.

Tests: `tests/header_test.py` (every header control at 1300 / 768 / 390 / 375, light and dark). Suites that used to
click a tab link of another section now call the link's `click()` directly, since those links are hidden until their
section is open.

## 13.4 Side menu and names (wide screens)
From 1100 px wide the section links become a fixed left side menu (232 px, navy) listing every page under its section,
with the app name and a "Working on" line (current project / budget / whole company) at the top. Below 1100 px the top
bar with four section tabs stays. Page layouts tuned by window width get a second range shifted by 232 px at start-up
(`hdShift`), so a page beside the menu lays out as it would in a window 232 px narrower. The shift is the menu's real
width: 72 px when the menu is collapsed; collapsing or opening it sets the ranges again from the original rules (O8).

Visible names (hashes and code keys unchanged): Home · Project: Project setup (#inputs), Profit split (#builder), Investor
statement (#investors), Builder statement (#breport) · Job costing: Job budget (#budget), Invoice review (#tocheck) ·
Payables and billing: Bills to pay (#payables), Trades and suppliers (#vendors), Client invoices (#billing). Phone short
section names: Home, Project, Costing, Payables.

The project / budget picker sits in a tinted "Working on" band with a large teal-bordered picker; Rename / New /
Duplicate / Delete are quiet text buttons beside it.

Side menu: each page has a line icon; "Collapse menu" at the bottom shrinks it to a 72 px icon rail (names as tooltips), remembered on
this device (`ec-sb`). The duplicate "Working on" box in the menu was removed (the band beside the picker shows it).
Colour mode: browsers without CSS `light-dark()` (Safari before 17.5, older Firefox) get a resolved copy of the colour rules
(`thFix`), swapped when Light / Dark is clicked.
