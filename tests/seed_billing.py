"""Make a seeded copy of a build: adds invented billing data + buyer upgrades (all names made up). usage: seed_billing.py in.html out.html
   Used by the module suites (invsave, irep, irset, dirty, morning, invarch, gmail). Works with the repo sample store (b-demo)."""
import json, sys, datetime as dt
src, dst = sys.argv[1], sys.argv[2]
h = open(src, encoding='utf-8').read()
TAG = '<script id="store" type="application/json">'
x = h.index(TAG) + len(TAG); y = h.index('</script>', x)
s = json.loads(h[x:y])
T = dt.date.today()
D = lambda n: (T + dt.timedelta(days=n)).isoformat()
A = lambda n: (T + dt.timedelta(days=n)).isoformat() + 'T16:00:00.000Z'
# the build folder's test store has budget b-karan / project longmoor; the repo's sample store has b-demo / maple
b = next((b for b in s['budgets'] if b['id'] == 'b-karan'), s['budgets'][0]); v = b['versions'][-1]
PJ = 'longmoor' if any(p['id'] == 'longmoor' for p in s['projects']) else s['projects'][0]['id']
it = {i['id']: i for i in v['items']}
def up(iid, uid, name, amt, by='Buyer', st='Approved'):
    it[iid].setdefault('ups', []).append({'id': uid, 'name': name, 'amt': amt, 'yes': st == 'Approved', 'by': by, 'status': st, 'note': ''})
up('i26', 'u-pot', 'Extra pot lights (6) — basement', 913.50)
up('i26', 'u-dim', 'Dimmer switches (4)', 294.00)
up('i26', 'u-ucab', 'Under-cabinet lighting', 630.00, st='Quoted')
up('i26', 'u-sof', 'Extra exterior soffit plugs', 315.00, by='Builder')
up('i33', 'u-qtz', 'Upgraded quartz in ensuite', 1890.00)
up('i23', 'u-bar', 'Basement wet bar rough-in', 2520.00)
for p in s['projects']:
    if p['id'] == PJ: p.setdefault('budget', {})['use'] = True
co = {'name': 'EliteCraft Homes Ltd.', 'addr': 'Unit 210, 4850 Example Dr NE\nCalgary, AB T3J 0X0', 'phone': '403-555-0100', 'email': 'billing@elitecraft.example', 'gstNo': '81234 5678 RT0001', 'etransfer': 'pay@elitecraft.example', 'chequeTo': 'EliteCraft Homes Ltd.'}
cu = [
 {'id': 'c1', 'name': 'Harpreet & Simran Dhillon', 'email': 'harpreet.dhillon@example.com', 'phone': '403-555-0142', 'addr': '42 Cornerstone Ave NE\nCalgary, AB T3N 1G8'},
 {'id': 'c2', 'name': 'Tom Brandt', 'email': 'tom.brandt@example.com', 'phone': '403-555-0177', 'addr': ''},
 {'id': 'c3', 'name': 'Megan Kowalski', 'email': 'megan.kowalski@example.com', 'phone': '587-555-0103', 'addr': '9 Example Way SW\nCalgary, AB'},
 {'id': 'c4', 'name': 'Lisa Chen', 'email': 'lisa.chen@example.com', 'phone': '403-555-0125', 'addr': '204 Cityscape Gdns NE\nCalgary, AB T3N 0N9'},
]
C = {c['id']: c for c in cu}
def inv(i, no, cust, job, date, terms, lines, sent=None, pays=(), void=None, proj=None):
    hist = [{'t': 'created', 'at': A(date - 1)}]
    o = {'id': 'iv%d' % i, 'no': no, 'issuedAt': A(date) if no else None, 'cust': cust, 'job': job, 'proj': proj, 'date': D(date), 'terms': terms, 'gst': True, 'gstRate': 0.05,
         'lines': [{'d': d, 'q': q, 'p': p, 'src': None} for d, q, p in lines], 'notes': '', 'etransfer': co['etransfer'] if no else None, 'chequeTo': co['chequeTo'] if no else None,
         'issuedWith': {'company': co, 'customer': C[cust]} if no else None, 'payments': [], 'void': None, 'replaces': None, 'replacedBy': None, 'hist': hist}
    if no: hist.append({'t': 'issued', 'at': A(date), 'no': no})
    sub = sum(round(q * p, 2) for _, q, p in lines); tot = round(sub * 1.05, 2)
    for k, sd in enumerate(sent or []):
        hist.append({'t': 'sent' if k == 0 else 'reminder', 'at': A(sd), 'to': C[cust]['email'], 'cc': '', 'subject': 'Invoice %s from EliteCraft Homes Ltd. — %s' % (no, job), 'body': 'Hi,\n\nAttached is invoice %s.\n\nThank you' % no, 'paidThen': 0, 'no': no})
    for k, (pd, amt) in enumerate(pays):
        o['payments'].append({'id': 'p%d%d' % (i, k), 'date': D(pd), 'method': 'E-transfer', 'amt': amt if amt else tot, 'ref': 'CAw93LmN'})
        hist.append({'t': 'payment', 'at': A(pd), 'amt': amt if amt else tot, 'method': 'E-transfer', 'ref': 'CAw93LmN', 'date': D(pd)})
    if void: o['void'] = {'date': D(void), 'reason': 'Wrong amount'}; hist.append({'t': 'void', 'at': A(void), 'reason': 'Wrong amount'})
    return o
yr = str(T.year)
N = lambda n: 'EC-%s-%04d' % (yr, n)
I = [
 inv(1, N(1), 'c3', 'Deck railing change (aluminum to glass)', -75, 15, [('Replace aluminum railing with glass panels', 1, 3400)], sent=[-75], pays=[(-62, 0)]),
 inv(2, N(2), 'c2', 'Garage heater gas line', -53, 15, [('Run gas line and install garage heater', 1, 1850)], sent=[-53, -23]),
 inv(3, N(3), 'c1', 'Basement wet bar rough-in', -39, 30, [('Plumbing rough-in for wet bar (supply + drain)', 1, 2400), ('Dedicated electrical circuit for bar fridge', 1, 650), ('Frame bulkhead to hide drain line', 1, 480)], sent=[-39], pays=[(-20, 1500)], proj=PJ),
 inv(4, N(4), 'c4', 'Kitchen backsplash upgrade', -32, 15, [('Upgrade backsplash to full-height tile', 1, 1820)], sent=[-32], void=-31),
 inv(5, N(5), 'c4', 'Kitchen backsplash upgrade', -32, 15, [('Upgrade backsplash to full-height tile', 1, 1280)], sent=[-32], pays=[(-19, 0)]),
 inv(6, N(6), 'c3', 'Hose bib + exterior outlet', -2, 0, [('Add frost-free hose bib at rear', 1, 320), ('Add exterior GFCI outlet at deck', 1, 200)]),
 inv(7, None, 'c2', 'Fence gate widening', 0, 15, [('Widen side fence gate to 5 ft', 1, 760)]),
]
I[3]['replacedBy'] = 'iv5'; I[4]['replaces'] = 'iv4'
# made-up backup folder ids, so the first background Sheets backup does not add "folder ids" as a new unsaved change
s.setdefault('bkFolders', {'budgets': 'SAMPLE-BK-BUDGETS-FOLDER', 'company': 'SAMPLE-BK-COMPANY-FOLDER', 'snapshots': 'SAMPLE-BK-SNAPSHOTS-FOLDER'})
s['billing'] = {'settings': {'prefix': 'EC', 'counters': {yr: 6}, 'company': co, 'templates': {}}, 'customers': cu, 'invoices': I}
h = h[:x] + json.dumps(s, ensure_ascii=False).replace('<', '\\u003c') + h[y:]
open(dst, 'w', encoding='utf-8').write(h)
print('seeded', dst)
