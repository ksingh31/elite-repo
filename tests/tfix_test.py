"""tfix: Typeform enquiries read by the old sync parser (name = email, "all_responses" blob) are repaired on open.
usage: python3 tests/tfix_test.py out/ALL-test.html
A test copy of the page is made with 3 broken enquiries (made-up data, example.com) shaped like the old parse:
  A  full record kept in raw.json: everything filled from it
  B  the user typed a name and a budget: those stay; the rest is filled
  C  raw.json cut short (not valid JSON): read from the old all_responses text instead
plus one enquiry added by hand (never touched). Checks: fields, raw answers with question titles, tfixed, saved for the team,
detail card "What they told us" (no ###, no all_responses), list rows, 390/1300 light/dark, no sideways scroll."""
import sys, os, json, re
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else __import__('paths').APP)
TFA = os.path.join(__import__('paths').OUT, os.path.basename(APP).replace('.html', '-tfix.html'))
SHOTS = os.path.join(__import__('paths').OUT, 'scratch/tfix'); os.makedirs(SHOTS, exist_ok=True)
INIT = open(os.path.join(HERE, 'tests/mock_init.js')).read()
Q = [('Fq01', 'Are you looking to build a new custom home or do an extensive renovation?'),
     ('Fq02', "If you’re building new, do you already have a lot or are you still searching?"),
     ('Fq03', "What’s your overall budget range?"), ('Fq04', 'What communities or areas are you considering? (optional)'),
     ('Fq05', 'When are you hoping to start your project?'), ('Fq06', 'Please share your name.'),
     ('Fq07', 'What is your email address?'), ('Fq08', 'What is your phone number?'), ('Fq09', 'How did you hear about Example Homes?')]

def rec(i, f, at):
    r = {'id': 'resp-tf%d' % i, 'submitted_at': at, 'form_id': 'FORMX', 'var_score': 0, 'time_to_complete': '00:01:12',
         'all_responses': '\n\n\n'.join('### %s\n\n%s' % (t, f[k]) for k, t in Q if k in f)}
    for k, _ in Q:
        if k in f: r['field_' + k] = f[k]
    return r

def old_parse(r):
    # what the old enq.js parser kept: every non-meta key as its own "answer", title = key
    return [{'key': k, 'title': k, 'type': '', 'value': str(v)} for k, v in r.items() if k not in ('id', 'form_id', 'submitted_at')]

def broken(i, f, at, over=None, cut=False):
    r = rec(i, f, at); js = json.dumps(r)
    if cut: js = js[:len(js) // 2]
    e = {'id': 'enqtf%d' % i, 'source': 'typeform', 'responseId': r['id'], 'createdAt': at.replace('Z', '.000Z'),
         'name': f['Fq07'], 'email': f['Fq07'], 'phone': '', 'address': '', 'projectType': '', 'budget': '', 'timeline': '', 'message': '',
         'raw': {'answers': old_parse(r), 'json': js}, 'status': 'new', 'owner': '', 'nextFollowUp': '2026-11-29', 'lostReason': '',
         'convertedProjectId': '', 'emails': [], 'notes': [], 'replies': []}
    if cut:  # no field_* answers kept for C: only the all_responses text
        e['raw']['answers'] = [a for a in e['raw']['answers'] if not a['key'].startswith('field_')]
    e.update(over or {})
    return e

FA = {'Fq01': 'New Build', 'Fq02': 'I already have land', 'Fq03': '$1M – $1.5M', 'Fq04': 'Sampletown', 'Fq05': 'Immediately',
      'Fq06': 'Alex Example', 'Fq07': 'alex@example.com', 'Fq08': '555-0100', 'Fq09': 'Google search'}
FB = {'Fq01': 'Renovation', 'Fq03': '$500K – $1M', 'Fq05': 'In 6 to 12 months', 'Fq06': 'Blair Sample', 'Fq07': 'blair@example.com',
      'Fq08': '555-0101', 'Fq09': 'A friend'}
FC = {'Fq01': 'New Build', 'Fq02': 'Still searching', 'Fq03': '$1.5M+', 'Fq04': 'Testville', 'Fq05': 'Next spring',
      'Fq06': 'Casey Demo', 'Fq07': 'casey@example.com', 'Fq08': '555-0102', 'Fq09': 'Example Homes website'}
ENQ = [broken(1, FA, '2026-11-27T18:30:00Z'),
       broken(2, FB, '2026-11-20T15:00:00Z', {'name': 'Sam Edited', 'budget': 'About 900k'}),
       broken(3, FC, '2026-10-02T09:15:00Z', cut=True),
       {'id': 'enqman1', 'source': 'manual', 'responseId': '', 'createdAt': '2026-11-25T10:00:00.000Z', 'name': 'Hand Added', 'email': 'hand@example.com',
        'phone': '', 'address': '', 'projectType': '', 'budget': '', 'timeline': '', 'message': '', 'raw': None, 'status': 'new', 'owner': '',
        'nextFollowUp': '2026-11-29', 'lostReason': '', 'convertedProjectId': '', 'emails': [], 'notes': [], 'replies': []}]

h = open(APP).read()
m = re.search(r'(<script id="store" type="application/json">)([\s\S]*?)(</script>)', h)
st = json.loads(m.group(2).replace('\\u003c', '<'))
st['enquiries'] = ENQ
st['salesSettings'] = {'formId': 'FORMX', 'formName': 'Website form', 'lastSync': '2026-11-29T23:45:00.000Z', 'fieldMap': {},
                       'fields': [{'key': k, 'title': k} for k in ['time_to_complete', 'var_score', 'all_responses'] + ['field_' + q for q, _ in Q]]}
h = h[:m.start(2)] + json.dumps(st).replace('<', '\\u003c') + h[m.end(2):]
open(TFA, 'w').write(h)

F = 0
def check(c, msg):
    global F
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: F += 1
NOMCP = "window.claude.use=(u=>n=>n==='mcp'?Promise.resolve(null):u(n))(window.claude.use);"
def page(br, w=1300, scheme='light', hsh='#enq'):
    ctx = br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
    pg = ctx.new_page(); pg.errs = []
    pg.on('pageerror', lambda e: pg.errs.append(str(e)))
    pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
    pg.add_init_script(INIT); pg.add_init_script(NOMCP)
    if scheme == 'dark': pg.add_init_script("try{localStorage.setItem('ec-theme','dark')}catch(_){}")
    pg.goto('file://' + TFA + hsh); pg.wait_for_timeout(1200)
    return pg
enqs = lambda pg: {e['id']: e for e in pg.evaluate('window.__co.store().enquiries||[]')}
def open_enq(pg, eid):
    pg.evaluate("(id=>{const S=window.__enq.state();S.sub='detail';S.id=id;window.__enq.draw();})('%s')" % eid); pg.wait_for_timeout(200)
def list_view(pg):
    pg.evaluate("(()=>{const S=window.__enq.state();S.sub='list';S.id=null;S.f='all';window.__enq.draw();})()"); pg.wait_for_timeout(200)
def sideways(pg): return pg.evaluate('document.documentElement.scrollWidth>innerWidth+1')

with sync_playwright() as p:
    br = p.chromium.launch()
    pg = page(br)
    for _ in range(40):
        if pg.evaluate('window.__pub') >= 1 and not pg.evaluate('window.__es.busy()'): break
        pg.wait_for_timeout(150)
    E = enqs(pg); a, b, c, man = E['enqtf1'], E['enqtf2'], E['enqtf3'], E['enqman1']
    got = lambda e: {k: e.get(k) for k in ('name', 'email', 'phone', 'address', 'projectType', 'budget', 'timeline', 'lotStatus', 'heardAbout')}
    check(got(a) == {'name': 'Alex Example', 'email': 'alex@example.com', 'phone': '555-0100', 'address': 'Sampletown', 'projectType': 'New Build',
                     'budget': '$1M – $1.5M', 'timeline': 'Immediately', 'lotStatus': 'I already have land', 'heardAbout': 'Google search'}, 'A all fields filled from raw.json %s' % got(a))
    check(b['name'] == 'Sam Edited' and b['budget'] == 'About 900k', 'B what the user typed stays (name %r, budget %r)' % (b['name'], b['budget']))
    check(b['projectType'] == 'Renovation' and b['timeline'] == 'In 6 to 12 months' and b['phone'] == '555-0101' and b['heardAbout'] == 'A friend' and b['address'] == '', 'B empty fields filled %s' % got(b))
    check(got(c) == {'name': 'Casey Demo', 'email': 'casey@example.com', 'phone': '555-0102', 'address': 'Testville', 'projectType': 'New Build',
                     'budget': '$1.5M+', 'timeline': 'Next spring', 'lotStatus': 'Still searching', 'heardAbout': 'Example Homes website'}, 'C read from all_responses when raw.json is cut short %s' % got(c))
    check(all(x.get('tfixed') == 1 for x in (a, b, c)) and 'tfixed' not in man and man['name'] == 'Hand Added', 'tfixed set on the 3 repaired; hand-added enquiry untouched')
    ta = [x['title'] for x in a['raw']['answers']]
    check(ta[:9] == [t for _, t in Q] and not any(x['key'] == 'all_responses' or x['key'] in ('var_score', 'time_to_complete') for x in a['raw']['answers']), 'A raw answers rebuilt with question titles, in form order (%d)' % len(ta))
    check(a['raw'].get('json') and c['raw'].get('json'), 'the original record text is kept (raw.json)')
    check(a['createdAt'] == '2026-11-27T18:30:00.000Z' and c['createdAt'] == '2026-10-02T09:15:00.000Z', 'createdAt is the Typeform submitted time')
    S = pg.evaluate('window.__co.store().salesSettings')
    check(not any(f['key'] == 'all_responses' for f in S['fields']) and any(f['title'] == 'Please share your name.' for f in S['fields']), 'Sales settings question list: real titles, no all_responses')
    check(pg.evaluate('window.__pub') >= 1 and not pg.evaluate('window.__co.isDirty()'), 'repair saved for the team on its own (publish %d)' % pg.evaluate('window.__pub'))
    sv = json.loads(re.search(r'<script id="store" type="application/json">([\s\S]*?)</script>', pg.evaluate('window.__html')).group(1).replace('\\u003c', '<'))
    se = {e['id']: e for e in sv['enquiries']}
    check(se['enqtf1']['name'] == 'Alex Example' and se['enqtf3'].get('tfixed') == 1, 'the team copy holds the repaired enquiries')
    # runs once
    n0 = pg.evaluate('window.__pub'); r = pg.evaluate('window.__tf.run()'); pg.wait_for_timeout(600)
    check(r == 0 and pg.evaluate('window.__pub') == n0 and pg.evaluate('window.__tf.broken()') == [], 'second run does nothing')
    # stats use the submitted time
    st = pg.evaluate("[...document.querySelectorAll('#v-enq .enq-stat')].map(x=>x.innerText)")
    check(st and st[0].split('\n')[1].strip() == pg.evaluate("String(window.__co.store().enquiries.filter(e=>e.createdAt.slice(0,10)>=new Date(Date.now()-6*864e5).toISOString().slice(0,10)).length)") , 'New enquiries this week counts by submitted time: %r' % (st[0] if st else ''))
    # list
    list_view(pg)
    row = pg.locator('#v-enq .enq-tr[data-id="enqtf1"]').inner_text()
    check('Alex Example' in row and 'New Build' in row and '$1M' in row and 'Start: Immediately' in row and 'Sampletown · Website form' in row, 'list row: name, project, start, budget, area · Website form')
    pg.screenshot(path=SHOTS + '/list-1300.png', full_page=False)
    # detail
    open_enq(pg, 'enqtf1')
    card = pg.locator('#v-enq .tf-card')
    check(card.count() == 1, 'detail: one "What they told us" card')
    ct = card.inner_text() if card.count() else ''
    check(all(t in ct for _, t in Q) and 'Sent Fri, Nov 27' in ct and 'Heard about us: Google search' in ct, 'card lists every question, the sent date and how they heard about us')
    check(ct.find(Q[0][1]) < ct.find(Q[5][1]) < ct.find(Q[8][1]), 'questions in form order')
    first = pg.evaluate("(()=>{const c=document.querySelectorAll('#v-enq .enq-dcol')[1];return c&&c.firstElementChild&&c.firstElementChild.classList.contains('tf-card')})()")
    check(first, 'card is at the top of the right column')
    V = pg.locator('#v-enq').inner_text()
    check('###' not in V and 'all_responses' not in V and 'var_score' not in V and 'time_to_complete' not in V and 'field_' not in V, 'no ###, all_responses, var_score or field_ keys on the page')
    check(pg.locator('#enq-ah').count() == 0, 'raw Form answers card replaced')
    pg.screenshot(path=SHOTS + '/detail-1300.png', full_page=True)
    open_enq(pg, 'enqtf3')
    V = pg.locator('#v-enq').inner_text()
    check('Still searching' in V and '###' not in V and 'all_responses' not in V, 'C detail clean too')
    check(not pg.errs, 'no page errors %s' % pg.errs[:2])
    pg.context.close()
    # sizes and dark
    for w in (375, 390, 768, 1300):
        for sc in ('light', 'dark'):
            pg = page(br, w, sc)
            list_view(pg)
            ok1 = not sideways(pg); pg.screenshot(path=SHOTS + '/list-%d-%s.png' % (w, sc), full_page=True)
            open_enq(pg, 'enqtf1')
            ok2 = not sideways(pg); pg.screenshot(path=SHOTS + '/detail-%d-%s.png' % (w, sc), full_page=True)
            V = pg.locator('#v-enq').inner_text()
            check(ok1 and ok2 and '###' not in V and not pg.errs, '%d %s: no sideways scroll, clean card, no errors' % (w, sc))
            pg.context.close()
    br.close()
os.remove(TFA)
print('ALL PASSED' if not F else '%d FAILED' % F)
sys.exit(1 if F else 0)
