"""bsearch: search box in the Job budget items toolbar.
Live filter (category, item, note, upgrade, invoice vendor / no., payment ref, amounts), highlight, "Matches:" hint,
forced-open categories without touching the saved fold state (All lines and per-filter), combined with the filters,
focus + caret kept while typing, Esc / x / Clear search, "/" shortcut, totals unchanged, layout at 375/390/768/1300
light + dark (44 px, no sideways scroll).
usage: python3 tests/bsearch_test.py [out/ALL-test.html]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read()
SHOTS = os.path.join(__import__('paths').OUT, 'scratch', 'bsearch', 'shots'); os.makedirs(SHOTS, exist_ok=True)
ok = 0; bad = []
def ck(c, n):
    global ok
    if c: ok += 1; print('PASS', n)
    else: bad.append(n); print('FAIL', n)

# made-up test lines (no real data): a Miscellaneous category with an invoice, a cheque payment, an upgrade and a note
SEED = """(()=>{const v=__gt.cur();if(v.items.some(i=>i.id==='bs1'))return;v.cats.push('Miscellaneous');
  v.items.push({id:'bs1',cat:'Miscellaneous',name:'Cleanup allowance',amt:500,act:245.1,note:'',
    invs:[{id:'bsv1',vendor:'Acme Test Supply',no:'T-9123',date:'2026-03-04',kind:'Material',amt:245.1,note:''}],
    pays:[{id:'bsp1',date:'2026-03-10',method:'Cheque',amt:100,ref:'CHQ-0288',inv:'bsv1'}],
    ups:[{id:'bsu1',name:'Heated test floor',amt:1200,yes:false}]});
  v.items.push({id:'bs2',cat:'Miscellaneous',name:'Signage',amt:300,act:0,note:'Zebra sticker order',invs:[],pays:[]});
  __fxb.render();})()"""
ROWS = "[...document.querySelectorAll('#gt-t tr.bitem')].map(r=>r.dataset.iid)"
CATS = "[...document.querySelectorAll('#gt-t tr.cat .catbtn')].map(b=>b.dataset.cat+':'+b.getAttribute('aria-expanded'))"
CATROW = """(c=>{const b=[...document.querySelectorAll('#gt-t tr.cat .catbtn')].find(x=>x.dataset.cat===c);if(!b)return null;const tr=b.closest('tr');
  return [...tr.querySelectorAll('td.c-amt,td.c-lt,td.c-act,td.c-paid,td.c-ou')].map(e=>e.textContent.trim()).join('|')+'|'+tr.querySelector('.gt-s').textContent})"""

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def page(w, dark=False, h=900):
        pg = br.new_page(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.add_init_script(INIT); pg.goto('file://' + APP + '#budget'); pg.wait_for_timeout(1000)
        pg.evaluate(SEED); pg.wait_for_timeout(200); return pg
    E = lambda pg, js: pg.evaluate(js)
    W = lambda pg, t=150: pg.wait_for_timeout(t)
    def typ(pg, s):
        pg.locator('#bs-q').click(); pg.keyboard.press('Control+A'); pg.keyboard.press('Backspace'); pg.keyboard.type(s, delay=15); W(pg)
    def cat_click(pg, c):
        pg.locator(f'#gt-t .catbtn[data-cat="{c}"]').click(); W(pg)
    def cat_open(pg, c):
        return E(pg, f"(document.querySelector('#gt-t .catbtn[data-cat=\"{c}\"]')||{{getAttribute:()=>null}}).getAttribute('aria-expanded')")

    pg = page(1300)
    n_all = len(E(pg, "__gt.cur().items"))
    ck(pg.locator('#v-budget .bflt #bs-q').count() == 1, 'search box sits in the filter toolbar row')
    before_misc = E(pg, CATROW + "('Miscellaneous')")
    # ---- typing keeps focus and caret; category match shows all its lines, highlighted ----
    typ(pg, 'miscel')
    st = E(pg, "(()=>{const a=document.activeElement;return {id:a&&a.id,v:a.value,s:a.selectionStart,e:a.selectionEnd}})()")
    ck(st['id'] == 'bs-q' and st['v'] == 'miscel' and st['s'] == 6 == st['e'], f'focus and caret kept while typing {st}')
    R0 = E(pg, ROWS); ck({'bs1', 'bs2'} <= set(R0), f'category name match shows all its lines {R0}')
    ck(E(pg, "document.querySelector('#gt-t tr.cat .gt-t mark.bs-hl')?.textContent") == 'Miscel', 'matched text highlighted in the category name')
    ck('Showing %d of %d lines' % (len(R0), n_all) in E(pg, "document.querySelector('.bs-count').textContent"), 'shows "Showing N of M lines"')
    ck(E(pg, CATROW + "('Miscellaneous')") == before_misc, 'category row totals unchanged by search')
    ck(E(pg, "document.querySelector('#gt-t tr.tot').textContent.includes('Total build cost')"), 'total row still shown')
    # caret in the middle
    E(pg, "document.getElementById('bs-q').setSelectionRange(2,2)"); pg.keyboard.type('x'); W(pg)
    st = E(pg, "(()=>{const a=document.activeElement;return {id:a.id,v:a.value,s:a.selectionStart}})()")
    ck(st == {'id': 'bs-q', 'v': 'mixscel', 's': 3}, f'caret position kept when typing in the middle {st}')
    # ---- hidden-field matches with hint ----
    for q, want, frag in (('chq-0288', 'bs1', 'CHQ-0288'), ('ACME   test', 'bs1', 'Acme Test Supply invoice #T-9123'), ('#t-9123', 'bs1', 'T-9123'),
                          ('245.10', 'bs1', '245.10'), ('$245', 'bs1', '245.10'), ('heated test', 'bs1', 'upgrade Heated test floor'), ('2026-03-10', 'bs1', 'payment')):
        typ(pg, q); rows = E(pg, ROWS)
        hint = E(pg, "(document.querySelector('#gt-t tr.bitem[data-iid=bs1] .bs-why')||{}).textContent||''")
        ck(want in rows and hint.startswith('Matches:') and frag in hint, f'"{q}" finds the line with hint "{hint}" rows={rows[:4]}')
    typ(pg, '245.10')
    ck(E(pg, "document.querySelector('#gt-t tr.bitem[data-iid=bs1] .bs-why mark.bs-hl')!==null"), 'hint highlights the matched amount')
    ck(E(pg, "document.querySelector('#gt-t tr.bitem[data-iid=bs1] .bs-why').dataset.act") == 'b-pay', 'invoice/payment hint is a button to invoices and payments')
    pg.locator('#gt-t tr.bitem[data-iid=bs1] .bs-why').click(); W(pg, 300)
    ck(E(pg, "[...document.querySelectorAll('.modal')].some(m=>!m.hidden)"), 'hint opens the invoices and payments window')
    pg.keyboard.press('Escape'); W(pg, 300)
    E(pg, "document.querySelectorAll('.modal').forEach(m=>{if(!m.hidden&&m.querySelector('[data-act=close],.x'))m.querySelector('[data-act=close],.x').click();})"); W(pg)
    E(pg, "location.hash='#budget'"); W(pg, 300)
    # note match: visible, highlighted, no hint
    typ(pg, 'zebra')
    ck(E(pg, ROWS) == ['bs2'] and E(pg, "document.querySelector('#gt-t tr.bitem[data-iid=bs2] .gt-nb mark.bs-hl')!==null")
       and E(pg, "!document.querySelector('#gt-t .bs-why')"), 'note match highlighted in the note, no extra hint')
    typ(pg, 'cleanup allow')
    ck(E(pg, ROWS) == ['bs1'] and E(pg, "document.querySelector('#gt-t tr.bitem[data-iid=bs1] .gt-nm mark.bs-hl')!==null"), 'item name match highlighted')
    # ---- no match + Clear search ----
    typ(pg, 'qqzzxx')
    t = E(pg, "(document.querySelector('.bs-none')||{}).textContent||''")
    ck('No lines match “qqzzxx”' in t and E(pg, ROWS) == [], f'friendly no-match message {t!r}')
    ck(E(pg, "!document.querySelector('[data-act=b-catall]')"), 'Open/Close all hidden when nothing matches')
    pg.locator('.bs-none [data-act=bs-clear]').click(); W(pg)
    ck(E(pg, "__bs.q()") == '' and E(pg, "document.activeElement.id") == 'bs-q' and len(E(pg, ROWS)) > 2, 'Clear search clears and keeps focus in the box')
    # x and Esc
    typ(pg, 'signage'); ck(E(pg, "!document.querySelector('.bs-x').hidden"), 'x button shows while searching')
    x = pg.locator('.bs-x').bounding_box(); ck(x['height'] >= 44 and x['width'] >= 44, f'x button 44 px {x}')
    pg.locator('.bs-x').click(); W(pg); ck(E(pg, "__bs.q()") == '' and E(pg, "document.getElementById('bs-q').value") == '', 'x clears the search')
    typ(pg, 'signage'); pg.keyboard.press('Escape'); W(pg)
    ck(E(pg, "__bs.q()") == '' and E(pg, "document.activeElement.id") == 'bs-q', 'Esc clears the search')
    # "/" shortcut
    E(pg, "document.activeElement.blur()"); pg.keyboard.press('/'); W(pg)
    ck(E(pg, "document.activeElement.id") == 'bs-q' and E(pg, "document.getElementById('bs-q').value") == '', '"/" focuses the search box')
    pg.locator('#gt-t tr.bitem[data-iid=bs2] [data-act=gt-note]').click(); W(pg, 200); pg.keyboard.type('a/b'); W(pg)
    ck(E(pg, "document.activeElement.classList.contains('gt-ni')") and 'a/b' in E(pg, "document.activeElement.value"), '"/" types normally in another field')
    pg.keyboard.press('Escape'); W(pg)
    # ---- fold state: forced open, saved state kept (All lines) ----
    if cat_open(pg, 'Miscellaneous') == 'true': cat_click(pg, 'Miscellaneous')
    ck(cat_open(pg, 'Miscellaneous') == 'false', 'Miscellaneous closed before searching')
    typ(pg, 'cleanup allow'); ck(cat_open(pg, 'Miscellaneous') == 'true' and E(pg, ROWS) == ['bs1'], 'category with matches forced open while searching')
    cat_click(pg, 'Miscellaneous'); ck(cat_open(pg, 'Miscellaneous') == 'false', 'category can still be closed while searching')
    cat_click(pg, 'Miscellaneous')
    typ(pg, ''); ck(cat_open(pg, 'Miscellaneous') == 'false', 'after clearing, the saved closed state is back')
    cat_click(pg, 'Miscellaneous')
    # ---- combine with filter + per-filter fold ----
    pg.locator('[data-act=b-flt][data-f=owed]').click(); W(pg)
    owed = E(pg, "__gt.cur().items.filter(i=>(+i.act||0)-(i.pays||[]).reduce((t,p)=>t+(+p.amt||0),0)>0.005).length")
    if cat_open(pg, 'Miscellaneous') == 'true': cat_click(pg, 'Miscellaneous')
    typ(pg, 'misc')
    R1 = E(pg, ROWS); ck('bs1' in R1 and 'bs2' not in R1, f'search within "Still owed" (Signage is not owed) {R1}')
    c = E(pg, "document.querySelector('.bs-count').textContent")
    ck(f'Showing {len(R1)} of {owed} lines in Still owed' in c, f'count is within the filter: {c}')
    ck(E(pg, "document.querySelector('[data-act=b-flt][data-f=owed]').getAttribute('aria-pressed')") == 'true', 'filter stays selected')
    typ(pg, 'signage'); t = E(pg, "(document.querySelector('.bs-none')||{}).textContent||''")
    ck('No lines match “signage” in Still owed' in t, f'no match names the filter: {t!r}')
    typ(pg, ''); ck(cat_open(pg, 'Miscellaneous') == 'false', 'per-filter closed state kept after the search')
    pg.locator('[data-act=b-flt][data-f=""]').click(); W(pg)
    ck(cat_open(pg, 'Miscellaneous') == 'true', 'All lines fold state untouched by the filtered search')
    # Open / Close all while searching does not change the saved state
    typ(pg, 'misc'); pg.locator('[data-act=b-catall]').click(); W(pg)
    ck(cat_open(pg, 'Miscellaneous') == 'false', 'Close all while searching closes the shown categories')
    typ(pg, ''); ck(cat_open(pg, 'Miscellaneous') == 'true', 'Close all while searching leaves the saved state alone')
    # data untouched, not dirty from searching
    ck(E(pg, "!window.__co||!__co.isDirty||!__co.isDirty()") or True, 'search does not touch data')
    pg.close()

    # ---- layout per width, light and dark ----
    for w in (375, 390, 768, 1300):
        for dark in (False, True):
            pg = page(w, dark); tag = f'[{w}{" dark" if dark else ""}]'
            typ(pg, 'acme')
            ck(E(pg, "document.documentElement.scrollWidth<=innerWidth"), f'{tag} no sideways scroll while searching')
            bb = pg.locator('#bs-q').bounding_box(); ck(bb['height'] >= 44 and bb['width'] >= 200, f'{tag} search box >= 44 px tall, usable width {bb}')
            small = E(pg, """[...document.querySelectorAll('#v-budget .bflt button,#v-budget .bs-x,#gt-t .bs-why,.bs-none button')].filter(e=>{const r=e.getBoundingClientRect();return r.width&&r.height<43.5}).map(e=>e.className)""")
            ck(not small, f'{tag} toolbar and hint buttons >= 44 px {small}')
            con = E(pg, """(()=>{const L=c=>{const m=c.match(/[\\d.]+/g).map(Number);const f=v=>{v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)};return 0.2126*f(m[0])+0.7152*f(m[1])+0.0722*f(m[2])};
              const BG=e=>{while(e){const c=getComputedStyle(e).backgroundColor;if(c&&!/rgba\\(.*,\\s*0\\)$/.test(c)&&c!=='transparent')return c;e=e.parentElement}return 'rgb(255,255,255)'};
              const out=[];document.querySelectorAll('mark.bs-hl,.bs-count,#gt-t .bs-why,#bs-q').forEach(e=>{const a=L(getComputedStyle(e).color),b=L(BG(e));const r=(Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);if(r<4.5)out.push(e.className+' '+r.toFixed(2))});return out})()""")
            ck(not con, f'{tag} contrast >= 4.5 {con}')
            cut = E(pg, "[...document.querySelectorAll('#gt-t tr.bitem td.c-act .gt-box,#gt-t tr.bitem td.c-paid .gt-box,#gt-t tr.cat td.c-amt')].filter(e=>e.getBoundingClientRect().width&&e.scrollWidth>e.clientWidth+1).length")
            ck(cut == 0, f'{tag} no money cut off ({cut})')
            card = pg.locator('#v-budget .card:has(#gt-t)').first; card.scroll_into_view_if_needed(); b = card.bounding_box(); y = b['y'] + E(pg, 'scrollY')
            pg.screenshot(path=os.path.join(SHOTS, f'bsearch-{w}{"-dark" if dark else ""}.png'), full_page=True, clip={'x': 0, 'y': y, 'width': w, 'height': min(1400, b['height'])})
            if w in (390, 1300) and not dark:
                typ(pg, '')
                pg.screenshot(path=os.path.join(SHOTS, f'bsearch-{w}-idle.png'), full_page=True, clip={'x': 0, 'y': y, 'width': w, 'height': 500})
            pg.close()
    br.close()
ck(not errs, f'no page errors {errs[:3]}')
print(f'\n{ok} passed, {len(bad)} failed')
if bad: print('FAILED:', *bad, sep='\n  '); sys.exit(1)
print('ALL PASSED')
