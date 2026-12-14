"""fixtc: Invoice review (#tocheck) display fixes.
usage: python3 tests/fixtc_test.py [out/ALL-sample.html]
Rows are injected through the Google Sheets mock (tests/tcmock.py, 17 rows), the same way tests/tc_test.py does.
The K:L write check builds the page once WITHOUT fixtc and compares the full write log of the same save sequence."""
import sys, os, re, json, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'out', 'ALL-sample.html'))
os.environ['APP_HTML'] = APP
sys.path.insert(0, HERE)
from tcmock import TCI
from playwright.sync_api import sync_playwright
ok, bad = [], []
def chk(n, c): (ok if c else bad).append(n); print(('PASS ' if c else 'FAIL ') + n, flush=True)
J = lambda pg, js: pg.evaluate(js)
MODS_BASE = 'payables,vendors,billing,backup,home,find,hdr,fixcore'
base = os.path.join(tempfile.mkdtemp(), 'base-sample.html')
r = subprocess.run([sys.executable, os.path.join(ROOT, 'build.py'), '--out', base, '--mods', MODS_BASE, '--store', 'sample'], capture_output=True, text=True)
assert r.returncode == 0, r.stdout + r.stderr
FREEZE = "{const _D=Date;const T=new _D('2026-11-29T15:30:00Z').getTime();window.Date=class extends _D{constructor(...a){super(...(a.length?a:[T]))}static now(){return T}};}"
NOTAB = "has no “To check” tab"

def new(b, url, extra='', w=1300, h=900, th='light'):
    pg = b.new_page(viewport={'width': w, 'height': h}, color_scheme=th); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.add_init_script(TCI + extra + (";localStorage.setItem('ec-theme','dark');" if th == 'dark' else ''))
    pg.goto('file://' + url + '#tocheck'); pg.wait_for_timeout(1300); return pg
def act(pg, r, k): pg.click(f'#tc-r{r} [data-act=tc-do][data-k={k}]'); pg.wait_for_timeout(150)
def vis_text(pg):  # visible page text written by the app (not sheet data: history and saved L lines)
    return J(pg, """(()=>{const c=document.querySelector('#v-tocheck').cloneNode(true);c.querySelectorAll('.eff,.hist,.st1').forEach(e=>e.remove());
      return c.innerText+'\\n'+document.querySelector('#tcpbar').innerText+'\\n'+document.querySelector('#tcleave').innerText})()""")

def save_sequence(pg):
    act(pg, 4, 'deldup'); pg.click('#tc-r4 [data-act=tc-saveone]'); pg.wait_for_timeout(500)
    pg.click('#tc-r4 [data-act=tc-reopen]'); pg.wait_for_timeout(150); pg.click('#tc-r4 [data-act=tc-saveone]'); pg.wait_for_timeout(500)
    pg.click('#tc-r8 .ck .cb'); pg.click('#tc-r9 .ck .cb'); pg.wait_for_timeout(150)
    pg.click('#tcbulk [data-act=tc-bulkdo][data-k=sugmove]'); pg.wait_for_timeout(150)
    pg.click('#tcpbar [data-act=tc-saveall]'); pg.wait_for_timeout(700)
    act(pg, 11, 'asis'); act(pg, 12, 'keep'); pg.click('#tcpbar [data-act=tc-saveall]'); pg.wait_for_timeout(700)
    pg.click('#nbar [data-act=nb-discard]'); pg.wait_for_timeout(100); pg.click('#qmok'); pg.wait_for_timeout(1500)
    return J(pg, 'window.__tcW')

with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    # ---------- K:L writes unchanged ----------
    logs = []
    for url in (base, APP):
        pg = new(b, url, FREEZE); logs.append(save_sequence(pg)); errs += pg.errs; pg.close()
    print('writes', len(logs[0]), len(logs[1]))
    chk('write log: same number of writes (%d)' % len(logs[0]), len(logs[0]) == len(logs[1]) and len(logs[0]) >= 6)
    chk('write log: same sheet ids, ranges and values', logs[0] == logs[1])
    chk('write log: only K:L of To check', all(re.fullmatch(r"'To check'!K(\d+):L\1", x['range']) for x in logs[1]))

    pg = new(b, APP)
    # ---------- 1. steps box + "answer" wording ----------
    t = vis_text(pg)
    chk('1 old "Resolve = decide" box gone', 'Resolve' not in t and pg.locator('#v-tocheck .explain').count() == 0)
    steps = [s.strip() for s in pg.locator('#v-tocheck .fxtc-steps li').all_inner_texts()]
    chk('1 three numbered steps ' + str(steps), [re.sub(r'\s+', ' ', s) for s in steps] == ['1 Pick an answer for each row.', '2 Check your answers in the list.', '3 Click Save answers to write them to the sheet.'])
    act(pg, 4, 'deldup'); act(pg, 5, 'keepboth')
    t = vis_text(pg)
    chk('1 no resolve / resolution / decision / decide in visible text', not re.search(r'resol|decision|decide', t, re.I))
    chk('1 pending bar says answers + "Save answers (2)"', '2 answers not saved' in pg.inner_text('#tcpbar') and 'Save answers (2)' in pg.inner_text('#tcpbar'))
    chk('1 staged row: "Answered, not saved" + "Save answer"', 'Answered, not saved' in pg.inner_text('#tc-r4') and pg.inner_text('#tc-r4 [data-act=tc-saveone]').strip() == 'Save answer')
    chk('1 data-act values and ids kept', all(pg.locator(s).count() == 1 for s in ['#tcpbar [data-act=tc-saveall]', '#tcpbar [data-act=tc-discardall]', '#tc-r4 [data-act=tc-saveone]', '#tc-r4 [data-act=tc-discardone]', '#tcname', '#tccnt']))
    # ---------- 2. two tiles + one line ----------
    tiles = [x.split('\n')[0].strip() for x in pg.locator('#v-tocheck .sumgrid > div').all_inner_texts()]
    chk('2 two tiles: Still to answer, Answered not saved ' + str(tiles), [x.lower() for x in tiles] == ['still to answer', 'answered, not saved'])
    more = pg.inner_text('#v-tocheck .fxtc-more')
    chk('2 the other two as one small line: ' + more, 'answers saved' in more and 'projected final cost' in more and pg.locator('#v-tocheck .fxtc-more').count() == 1)
    fs = J(pg, "parseFloat(getComputedStyle(document.querySelector('#v-tocheck .fxtc-more')).fontSize)")
    chk('2 line is small text (%.1fpx)' % fs, fs <= 13.5)
    # ---------- 4. counts labelled ----------
    open_n = J(pg, "__tcdbg.TC().items.filter(i=>i.status!=='resolved').length")
    pend = J(pg, "__tcdbg.TC().items.filter(i=>i.status!=='resolved'&&i.pending).length")
    shown = pg.locator('#v-tocheck article.tc').count() - pg.locator('#v-tocheck .rs').count()
    pl = pg.inner_text('#v-tocheck .prog .pl'); lh = pg.inner_text('#v-tocheck .listhead h3 >> nth=0')
    print(' counts', open_n, pend, shown, '|', pl, '|', lh)
    chk('4 "%d still to answer" = open rows minus answered-not-saved' % (open_n - pend), '%d still to answer' % (open_n - pend) in pl)
    chk('4 list heading "%d rows shown" = cards in the list (answered-not-saved included)' % shown, '(%d rows shown)' % shown in lh and shown == open_n)
    chk('4 tile "Still to answer" matches the progress line', pg.inner_text('#v-tocheck .sumgrid > div >> nth=0').split('\n')[1].strip() == str(open_n - pend))
    chk('4 tile "Answered, not saved" = 2', pg.inner_text('#v-tocheck .sumgrid > div >> nth=1').split('\n')[1].strip() == '2')
    errs += pg.errs; pg.close()
    # ---------- 3. nothing under the sticky bar ----------
    for w in (1300, 768, 390, 375):
        for th in ('light', 'dark'):
            pg = new(b, APP, w=w, th=th); act(pg, 4, 'deldup'); pg.wait_for_timeout(200)
            geo = J(pg, """(()=>{const f=document.querySelector('#v-tocheck .filters');const y=f.getBoundingClientRect().top+scrollY;
               scrollTo(0,y-5);return 1})()""")
            pg.wait_for_timeout(150)
            g = J(pg, """(()=>{const r=e=>e.getBoundingClientRect();const f=r(document.querySelector('#v-tocheck .filters')),b=r(document.querySelector('#tcpbar'));
               return {f:[f.top,f.bottom],b:[b.top,b.bottom],sw:document.documentElement.scrollWidth,iw:innerWidth}})()""")
            if w > 640: okc = g['f'][0] >= g['b'][1] - 0.5
            else: okc = g['f'][1] <= g['b'][0] + 0.5
            # focus a chip with the keyboard path: it must land outside the bar
            J(pg, "scrollTo(0,document.body.scrollHeight)"); pg.wait_for_timeout(100)
            J(pg, "document.querySelector('#v-tocheck .filters [data-act=tc-grp]').focus()"); pg.wait_for_timeout(150)
            g2 = J(pg, """(()=>{const r=e=>e.getBoundingClientRect();const f=r(document.activeElement),b=r(document.querySelector('#tcpbar'));return [f.top,f.bottom,b.top,b.bottom]})()""")
            ok2 = (g2[0] >= g2[3] - 0.5) if w > 640 else (g2[1] <= g2[2] + 0.5)
            # last card bottom reachable above a bottom bar on phones
            J(pg, "scrollTo(0,document.documentElement.scrollHeight)"); pg.wait_for_timeout(150)
            g3 = J(pg, """(()=>{const l=[...document.querySelectorAll('#v-tocheck > *')].filter(e=>e.offsetHeight).pop().getBoundingClientRect(),b=document.querySelector('#tcpbar').getBoundingClientRect();return [l.bottom,b.top]})()""")
            ok3 = w > 640 or g3[0] <= g3[1] + 0.5
            chk(f'3 {w} {th}: chips clear of bar {g["f"]} vs {g["b"]}, focus clear, end clear, no h-scroll', okc and ok2 and ok3 and g['sw'] <= g['iw'])
            small = J(pg, """[...document.querySelectorAll('#tcpbar button,#v-tocheck .filters button,#v-tocheck [data-act=tc-saveone],#v-tocheck [data-act=tc-reload]')].filter(e=>e.offsetParent).filter(e=>e.getBoundingClientRect().height<43.5).map(e=>e.textContent.trim())""")
            chk(f'3 {w} {th}: tap targets >= 44px {small}', not small)
            errs += pg.errs; pg.close()
    # ---------- 5. empty ----------
    for w in (1300, 390):
        pg = new(b, APP, ";window.__tcRows=window.__tcRows.slice(0,1);", w=w)
        t = pg.inner_text('#v-tocheck')
        chk(f'5 {w} empty: plain sentence', 'Nothing to review. When the team’s invoice sheet has rows that do not match the budget, they show up here.' in t)
        chk(f'5 {w} empty: refresh control kept', pg.locator('#v-tocheck [data-act=tc-reload]').count() == 1 and pg.is_visible('#v-tocheck [data-act=tc-reload]'))
        chk(f'5 {w} empty: no steps, no name field, no tiles', pg.locator('#v-tocheck .fxtc-steps, #tcname, #v-tocheck .sumgrid').count() == 0)
        errs += pg.errs; pg.close()
    # ---------- 6. read error ----------
    pg = new(b, APP, ";window.__tcFailRead='Internal error';"); pg.wait_for_timeout(2500)
    t = pg.inner_text('#v-tocheck')
    chk('6 error: plain message', 'Could not read the invoice sheet.' in t and 'Check your connection and click Try again.' in t)
    chk('6 error: button reads "Try again" (same data-act)', pg.inner_text('#v-tocheck [data-act=tc-reload]').strip() == 'Try again')
    n0 = J(pg, 'window.__tcGets'); J(pg, "window.__tcFailRead=0"); pg.click('#v-tocheck [data-act=tc-reload]'); pg.wait_for_timeout(800)
    chk('6 Try again reads again and shows rows', J(pg, 'window.__tcGets') > n0 and pg.locator('#v-tocheck article.tc').count() == 17)
    errs += pg.errs; pg.close()
    pg = new(b, APP, ";window.__tcFailRead='Unable to parse range: \\'To check\\'!A3:L';")
    chk('6 missing tab keeps its own message', NOTAB in pg.inner_text('#v-tocheck') and 'Could not read' not in pg.inner_text('#v-tocheck'))
    errs += pg.errs; pg.close()
    chk('no script errors ' + str(errs[:3]), not errs)
print(len(ok), '/', len(ok) + len(bad)); [print('FAILED:', x) for x in bad]
sys.exit(1 if bad else 0)
