"""assign: "Assigned to" on enquiries. usage: python3 tests/assign_test.py out/ALL-test.html
Team list in Sales settings (add / rename / remove), "Who are you?" once per browser, the detail dropdown, chips in
list and board, the Assigned to filter (Anyone / Me / Unassigned / person), enquiries added by hand start assigned to me,
status history + timeline note, autosave through enqsave, "Assigned to" as the last column of the Enquiries backup sheet,
375/390/768/1300 light + dark. Mocked connectors are the ones of tests/enqsave_test.py. All names are made up."""
import sys, os, re, json
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/assign'); os.makedirs(SHOTS, exist_ok=True)
INIT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mock_init.js')).read()
_src = open(os.path.join(HERE, 'tests/enqsave_test.py'), encoding='utf-8').read()
WRAP = re.search(r"WRAP = r'''(.*?)'''", _src, re.S).group(1)
F = 0
def check(c, msg):
    global F
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: F += 1
def page(br, w=1300, scheme='light', h='#enq', n=3, pre=''):
    ctx = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
    pg.add_init_script('window.__tfN=%d;%s' % (n, pre)); pg.add_init_script(INIT); pg.add_init_script(WRAP)
    if scheme == 'dark': pg.add_init_script("try{localStorage.setItem('ec-theme','dark')}catch(_){}")
    pg.goto('file://' + APP + h); pg.wait_for_timeout(900)
    return pg
def idle(pg, ms=20000):
    calm = 0
    for _ in range(ms // 150):
        b = pg.evaluate("window.__es.busy()||window.__is.queued()||window.__ia.busy()")
        calm = 0 if b else calm + 1
        if calm >= 4: break
        pg.wait_for_timeout(150)
    pg.wait_for_timeout(100)
enqs = lambda pg: pg.evaluate('window.__co.store().enquiries||[]')
team = lambda pg: pg.evaluate('window.__as.team()')
dirty = lambda pg: pg.evaluate('window.__co.isDirty()')
saved = lambda pg: json.loads(pg.evaluate("window.__html.match(/<script id=\"store\" type=\"application\\/json\">([\\s\\S]*?)<\\/script>/)[1]").replace('\\u003c', '<'))
def cells(pg, sid, tab):
    c = pg.evaluate('window.__cells'); out = {}
    for k, v in c.items():
        a, t, r = k.split('|')
        if a == sid and t == "'" + tab + "'": out[int(r)] = v
    return [out[r] for r in sorted(out)]
def sheet_id(pg): return (pg.evaluate('window.__co.store().salesSettings||{}').get('backup') or {}).get('sheet')
def go(pg, sub, eid=None, f='all', view=None):
    pg.evaluate("(a=>{const S=window.__enq.state();S.sub=a[0];S.id=a[1];S.f=a[2];if(a[3])S.view=a[3];window.__enq.draw();window.scrollTo(0,0);})(%s)" % json.dumps([sub, eid, f, view])); pg.wait_for_timeout(200)
def rows(pg): return pg.evaluate("[...document.querySelectorAll('#v-enq .enq-tr[data-id]')].map(r=>r.dataset.id)")
def layout(pg, tag):
    check(pg.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'no horizontal scroll ' + tag)
    small = pg.evaluate('''[...document.querySelectorAll('#v-enq button,#v-enq select,#v-enq input')]
      .filter(e=>e.offsetParent&&e.getBoundingClientRect().height>0).filter(e=>{const r=e.getBoundingClientRect();return r.height<43.5||(r.width<43.5&&e.type!=='checkbox')}).map(e=>(e.dataset.act||e.id||e.tagName)+':'+Math.round(e.getBoundingClientRect().width)+'x'+Math.round(e.getBoundingClientRect().height)).slice(0,6)''')
    check(not small, 'tap targets >= 44px ' + tag + ' ' + str(small))
    cut = pg.evaluate('''[...document.querySelectorAll('#v-enq .enq-money,#v-enq .enq-stat .v,#v-enq .as-chip')].filter(e=>e.offsetParent&&e.scrollWidth>e.clientWidth+1).length''')
    check(cut == 0, 'no cut-off money / chips ' + tag)

with sync_playwright() as p:
    br = p.chromium.launch()
    pg = page(br); idle(pg, 30000)
    E = enqs(pg)
    check(len(E) == 3, 'three website enquiries imported (%d)' % len(E))
    e0 = sorted(E, key=lambda e: e['responseId'])[0]['id']
    # ---- no team yet
    check(pg.locator('#as-filter').count() == 0 and pg.locator('.as-who').count() == 0, 'no team: no Assigned to filter and no "Who are you?" note')
    go(pg, 'detail', e0)
    check(pg.locator('#as-sel option').count() == 1 and pg.locator('.as-hint [data-act="enq-nav"]').count() == 1, 'no team: detail dropdown has only Unassigned, with a link to Sales settings')
    pg.click('.as-hint [data-act="enq-nav"]'); pg.wait_for_timeout(200)
    check(pg.locator('#as-h').count() == 1, 'Sales settings shows the Sales team card')
    # ---- team: add by Enter and by the button, duplicates refused
    pg.fill('#as-new', '  Pat   Example '); pg.press('#as-new', 'Enter'); pg.wait_for_timeout(150)
    pg.fill('#as-new', 'Robin Sample'); pg.click('[data-act="as-add"]'); pg.wait_for_timeout(150)
    T = team(pg)
    check([t['name'] for t in T] == ['Pat Example', 'Robin Sample'] and all(t['id'] for t in T), 'two people added, spaces tidied %s' % [t['name'] for t in T])
    check(pg.evaluate('document.activeElement.id') == 'as-new' and pg.input_value('#as-new') == '', 'focus back in the empty Add a person box')
    pg.fill('#as-new', 'pat example'); pg.press('#as-new', 'Enter'); pg.wait_for_timeout(150)
    check(len(team(pg)) == 2 and 'already on the team' in pg.locator('#as-err').inner_text(), 'duplicate name refused with a message')
    pg.fill('#as-new', ''); pg.click('[data-act="as-add"]'); pg.wait_for_timeout(100)
    check('Type a name' in pg.locator('#as-err').inner_text(), 'empty name refused')
    pat, rob = T[0]['id'], T[1]['id']
    idle(pg)
    check((saved(pg).get('salesSettings') or {}).get('team') == T and not dirty(pg), 'team saved for the team on its own (salesSettings.team)')
    pg.screenshot(path=SHOTS + '/settings-1300.png', full_page=True)
    # ---- who am I: once per browser
    go(pg, 'list')
    check(pg.locator('.as-who #as-me-b').count() == 1 and pg.locator('#as-filter').count() == 1, 'list: "Who are you?" note and Assigned to filter shown')
    pg.screenshot(path=SHOTS + '/list-who-1300.png')
    pg.select_option('#as-me-b', pat); pg.wait_for_timeout(200)
    check(pg.evaluate("localStorage.getItem('ec-enq-me')") == pat and pg.locator('.as-who').count() == 0, 'picked Pat: remembered on this browser, note gone')
    check(pg.evaluate("(document.querySelector('#as-filter option[value=me]')||{}).textContent") == 'Me (Pat Example)', 'filter shows "Me (Pat Example)"')
    # ---- assign in the detail
    go(pg, 'detail', e0)
    opts = pg.evaluate("[...document.querySelectorAll('#as-sel option')].map(o=>o.textContent)")
    check(opts == ['Unassigned', 'Pat Example', 'Robin Sample'], 'detail dropdown: Unassigned + team %s' % opts)
    h = pg.evaluate("document.querySelector('#as-sel').getBoundingClientRect().height")
    check(h >= 44, 'dropdown is at least 44 px high (%d)' % h)
    p0 = pg.evaluate('window.__pub')
    pg.select_option('#as-sel', rob); pg.wait_for_timeout(100)
    check(pg.locator('.as-stage').count() == 1 and not pg.evaluate("window.__co.store().enquiries.find(e=>e.id===%s).assignee" % json.dumps(pg.evaluate('window.__enq.state().id'))), 'Assigned to waits for Save (gmenq round 3: staged)')
    pg.click('[data-act="as-ssave"]'); pg.wait_for_timeout(100)  # expectation changed on purpose: the dropdown is staged until Save
    e = next(x for x in enqs(pg) if x['id'] == e0)
    hh = e.get('statusHistory', [])[-1]
    check(e.get('assignee') == rob, 'enquiry.assignee is the person id')
    check(hh.get('kind') == 'assign' and hh.get('from') == '' and hh.get('to') == rob and hh.get('toName') == 'Robin Sample' and hh.get('by') == 'Pat Example' and hh.get('at'), 'status history: who (Pat) and when %s' % hh)
    check(any(n.get('kind') == 'status' and n['text'].startswith('Assigned to Robin Sample') and 'by Pat Example' in n['text'] for n in e['notes']), 'timeline note "Assigned to Robin Sample · by Pat Example"')
    check(pg.evaluate("document.querySelector('#as-sel').value") == rob and 'Assigned to Robin Sample' in pg.locator('.enq-tl').inner_text(), 'dropdown and timeline show the change')
    idle(pg)
    sv = next(x for x in saved(pg)['enquiries'] if x['id'] == e0)
    check(pg.evaluate('window.__pub') > p0 and sv.get('assignee') == rob and not dirty(pg), 'autosaved like other enquiry edits (no Save for team needed)')
    sid = sheet_id(pg)
    en = cells(pg, sid, 'Enquiries')
    check(bool(en) and en[0][-1] == 'Assigned to', 'backup sheet: "Assigned to" is the last column of Enquiries (%s)' % (en[0][-3:] if en else None))
    row = next((r for r in en[1:] if r[0] == e0), None)
    check(row is not None and row[-1] == 'Robin Sample' and all(r[-1] == '' for r in en[1:] if r[0] != e0) and len(set(len(r) for r in en)) == 1, 'backup sheet: Robin on that row, others empty, all rows the same width')
    st = cells(pg, sid, 'Status history')
    check(any(r[0] == e0 and r[3] == 'Unassigned' and r[4] == 'Robin Sample' and r[5] == 'Pat Example' and r[6].startswith('Assigned to changed') for r in st[1:]), 'backup sheet: assignment row in Status history')
    check(not any('Assigned to' in r[3] for r in st[1:]), 'the assignment note is not read again as a status change')
    # ---- list chip, board chip, filter
    go(pg, 'list')
    chip = pg.evaluate("(()=>{const r=document.querySelector('#v-enq .enq-tr[data-id=\"%s\"] .as-chip');return r?r.innerText:''})()" % e0)
    check('Robin Sample' in chip and pg.locator('#v-enq .enq-tr .as-chip').count() == 1, 'list: chip on the assigned row only (%r)' % chip)
    pg.screenshot(path=SHOTS + '/list-1300.png')
    def filt(v):
        pg.select_option('#as-filter', v); pg.wait_for_timeout(250); return rows(pg)
    check(filt(rob) == [e0], 'filter Robin: 1')
    check(filt('me') == [], 'filter Me (Pat): none yet')
    check(len(filt('-')) == 2 and e0 not in rows(pg), 'filter Unassigned: the other 2')
    check(pg.evaluate("localStorage.getItem('ec-enq-asf')") == '-', 'filter remembered on this browser')
    check(len(filt('')) == 3, 'filter Anyone: all 3')
    go(pg, 'list', view='board')
    check(pg.locator('#v-enq .enq-bc[data-id="%s"] .as-chip' % e0).count() == 1, 'board: chip on the card')
    pg.select_option('#as-filter', rob); pg.wait_for_timeout(250)
    check(pg.evaluate("[...document.querySelectorAll('#v-enq .enq-bc')].map(c=>c.dataset.id)") == [e0], 'board follows the filter')
    pg.screenshot(path=SHOTS + '/board-1300.png')
    pg.select_option('#as-filter', ''); pg.wait_for_timeout(150)
    go(pg, 'list', view='list')
    # ---- added by hand: assigned to me
    pg.click('.enq-hacts [data-act="enq-add"]'); pg.wait_for_timeout(200)
    pg.fill('#enq-a-name', 'Morgan Testcase'); pg.fill('#enq-a-email', 'morgan@example.com'); pg.click('[data-act="enq-asave"]'); pg.wait_for_timeout(300)
    m = next(x for x in enqs(pg) if x['name'] == 'Morgan Testcase')
    check(m.get('assignee') == pat and m['statusHistory'][-1].get('kind') == 'assign' and m['statusHistory'][-1].get('why') == 'new enquiry', 'new manual enquiry starts assigned to me (Pat), with history')
    check(pg.evaluate("document.querySelector('#as-sel').value") == pat, 'its detail shows Pat')
    go(pg, 'list'); check(filt('me') == [m['id']], 'filter Me now shows it'); filt('')
    # ---- unassign from the dropdown
    go(pg, 'detail', m['id']); pg.select_option('#as-sel', ''); pg.wait_for_timeout(100); pg.click('[data-act="as-ssave"]'); pg.wait_for_timeout(100)
    m2 = next(x for x in enqs(pg) if x['id'] == m['id'])
    check('assignee' not in m2 and m2['statusHistory'][-1]['toName'] == 'Unassigned' and m2['statusHistory'][-1]['fromName'] == 'Pat Example', 'set back to Unassigned, recorded')
    # ---- rename
    go(pg, 'settings')
    pg.fill('#as-n-' + rob, 'Robin S.'); pg.press('#as-n-' + rob, 'Enter'); pg.wait_for_timeout(200)
    check(team(pg)[1]['name'] == 'Robin S.', 'renamed by typing')
    pg.fill('#as-n-' + rob, ''); pg.press('#as-n-' + rob, 'Enter'); pg.wait_for_timeout(200)
    check(team(pg)[1]['name'] == 'Robin S.' and 'empty' in pg.locator('#as-err').inner_text() and pg.input_value('#as-n-' + rob) == 'Robin S.', 'empty rename refused, name put back')
    go(pg, 'list')
    check('Robin S.' in pg.evaluate("document.querySelector('#v-enq .enq-tr[data-id=\"%s\"] .as-chip').innerText" % e0), 'chip shows the new name')
    # ---- remove: asks first when someone has enquiries; they become Unassigned
    go(pg, 'settings')
    pg.click('[data-act="as-del"][data-pid="%s"]' % rob); pg.wait_for_timeout(200)
    check(pg.locator('#qmodal').is_visible() and 'Unassigned' in pg.locator('#qmx').inner_text(), 'remove asks first (1 enquiry becomes Unassigned)')
    pg.locator('#qmodal [data-act="q-cancel"]').click(); pg.wait_for_timeout(150)
    check(len(team(pg)) == 2, 'Cancel keeps Robin')
    pg.click('[data-act="as-del"][data-pid="%s"]' % rob); pg.wait_for_timeout(200); pg.click('#qmok'); pg.wait_for_timeout(300)
    e = next(x for x in enqs(pg) if x['id'] == e0)
    check([t['name'] for t in team(pg)] == ['Pat Example'] and 'assignee' not in e and e['statusHistory'][-1]['fromName'] == 'Robin S.' and e['statusHistory'][-1]['why'] == 'removed from the team', 'removed: enquiry unassigned, history keeps Robin')
    idle(pg)
    S = saved(pg)
    check(S['salesSettings']['team'] == team(pg) and not dirty(pg), 'removal saved on its own')
    # unsaved changes list words
    check(pg.evaluate("window.__as.kw()") == 'assigned to', 'unsaved-changes list names the field "assigned to"')
    check(not pg.errs, 'no page errors %s' % pg.errs[:3])
    pg.context.close()

    # ---- screens: 375 / 390 / 768 / 1300, light + dark
    for w in (375, 390, 768, 1300):
        for sc in ('light', 'dark'):
            pg = page(br, w, sc); idle(pg, 30000)
            pg.evaluate("""(()=>{const s=window.__co.store();const W=s.salesSettings;W.team=[{id:'pA',name:'Alexandra Longname-Example'},{id:'pB',name:'Sam Q'}];
              s.enquiries.forEach((e,i)=>{if(i<2)e.assignee=i?'pB':'pA';});window.__es.persist();})()""")
            tag = '%d %s' % (w, sc)
            go(pg, 'list', view='list'); layout(pg, 'list+who ' + tag); pg.screenshot(path=SHOTS + '/list-%d-%s.png' % (w, sc), full_page=True)
            pg.evaluate("window.__as.setMe('pB')")
            go(pg, 'list', view='board'); layout(pg, 'board ' + tag); pg.screenshot(path=SHOTS + '/board-%d-%s.png' % (w, sc), full_page=True)
            go(pg, 'list', view='list')
            eid = pg.evaluate("window.__co.store().enquiries[0].id")
            go(pg, 'detail', eid); layout(pg, 'detail ' + tag)
            pg.locator('#as-sel').scroll_into_view_if_needed(); pg.screenshot(path=SHOTS + '/detail-%d-%s.png' % (w, sc))
            go(pg, 'settings'); layout(pg, 'settings ' + tag)
            pg.locator('#as-h').scroll_into_view_if_needed(); pg.screenshot(path=SHOTS + '/settings-%d-%s.png' % (w, sc))
            check(not pg.errs, 'no page errors ' + tag + ' ' + str(pg.errs[:2]))
            pg.context.close()
    br.close()
print('ALL PASSED' if F == 0 else '%d FAILED' % F)
sys.exit(1 if F else 0)
