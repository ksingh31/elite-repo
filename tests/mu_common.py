"""Shared harness for the several-people save tests (tests/multiuser_test.py, tests/fix_rsync_test.py).
Each person is a separate browser context (another device); a second page in the same context is another tab of the
same browser. The host is simulated:
  - publish: the mock in tests/mock_init.js (window.__pub counts publishes, window.__html is the last page published);
    window.__pubMode = 'hang' makes a publish never answer, 'conflict' / 'fail' make it throw;
  - the host's reload after a save: navigate the other pages to the HTML just published (go());
  - the room (presence): each page's presence is kept in window.__me; tick(pages) hands every page the others'
    presence as its peers, like the room does (delivery is explicit, so a test decides who heard what and when)."""
import os, sys, json
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
MOCK = open(os.path.join(T, 'mock_init.js')).read()
TAG = '<script id="store" type="application/json">'
HOST = MOCK + r"""
;(function(){const u=window.claude.use;window.claude.use=n=>u(n).then(x=>{if(!x||n!=='artifact')return x;const p=x.publish;
  return {publish:async h=>{const m=window.__pubMode;
    if(m==='hang'){window.__hung=(window.__hung||0)+1;return new Promise(()=>{});}
    if(m){await new Promise(r=>setTimeout(r,30));throw {code:m==='fail'?'upstream_error':m,message:m};}
    return p(h);}};});})();
"""
ROOM = r'''(()=>{const u=window.claude.use;window.__peers=[];window.__pres=[];window.__me={};
window.claude.use=n=>n==='room'?Promise.resolve({presence:async p=>{window.__pres.push(p);window.__me=Object.assign({},window.__me,p);},
  peers:()=>window.__peers,onPeers:()=>()=>{},emit:async()=>{},on:()=>()=>{},connected:()=>true}):u(n);})();'''


def store_of(html):
    x = html.index(TAG) + len(TAG); return json.loads(html[x:html.index('</script>', x)])


def write_store(src, dst, fn):
    h = open(src, encoding='utf-8').read(); x = h.index(TAG) + len(TAG); y = h.index('</script>', x)
    st = json.loads(h[x:y]); fn(st)
    open(dst, 'w', encoding='utf-8').write(h[:x] + json.dumps(st).replace('<', '\\u003c') + h[y:]); return dst


def ev(pg, js, arg=None, default=None):
    try: return pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)
    except Exception: return default


ITEMS = 'window.__co.store().budgets[0].versions.at(-1).items'


class Harness:
    def __init__(self, br, tmp):
        self.br = br; self.tmp = tmp; os.makedirs(tmp, exist_ok=True)

    def file(self, name, html):
        p = os.path.join(self.tmp, name); open(p, 'w', encoding='utf-8').write(html); return p

    def ctx(self, w=1300, room=True, extra='', scheme='light'):
        c = self.br.new_context(viewport={'width': w, 'height': 900}, color_scheme=scheme)
        c.add_init_script(extra + HOST)
        if room: c.add_init_script(ROOM)
        return c

    def page(self, c, path, h='#budget', wait=900):
        pg = c.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)))
        pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
        pg.goto('file://' + path + h); pg.wait_for_timeout(wait)
        return pg

    def go(self, pg, path, h='#budget', wait=1300):
        pg.goto('file://' + path + h); pg.wait_for_timeout(wait)

    def edit(self, pg, js, arg=None):
        """change the data the way the app does (store + persist): js sees s (store), v (current version), I(id)"""
        pg.evaluate('a=>window.__sync.edit(s=>{const b=s.budgets[0],v=b.versions.at(-1),I=id=>v.items.find(i=>i.id===id);' + js + '})',
                    arg if arg is not None else 0)

    def save(self, pg, wait=8000):
        """Save for team; returns the published HTML file, or None when nothing was published (the save ended without
        publishing, or nothing within `wait` ms)"""
        n = ev(pg, 'window.__pub', default=0) or 0
        pg.mouse.click(5, 5)
        ev(pg, '()=>{window.__co2.save();}')
        js = "n=>window.__pub>n||(window.__t0s&&Date.now()-window.__t0s>600&&document.getElementById('busy').hidden)"
        ev(pg, '()=>{window.__t0s=Date.now();}')
        try: pg.wait_for_function(js, arg=n, timeout=wait)
        except Exception: return None
        if not (ev(pg, 'window.__pub', default=0) or 0) > n: return None
        # an automatic save that follows straight away is part of what the others reload to
        k = pg.evaluate('window.__pub')
        for i in range(8):
            pg.wait_for_timeout(300); k2 = pg.evaluate('window.__pub')
            if k2 == k and i >= 2: break
            k = k2
        self.n = getattr(self, 'n', 0) + 1
        return self.file('pub-%d.html' % self.n, pg.evaluate('window.__html'))

    def tick(self, pgs):
        """the room delivers presence: every page in pgs hears the others in pgs (and only them)"""
        me = [ev(pg, 'window.__me', default={}) or {} for pg in pgs]
        for k, pg in enumerate(pgs):
            others = [{'peer': 'p%d' % j, 'sameTab': False, 'isMe': False, 'kind': 'viewer', 'presence': me[j]} for j in range(len(pgs)) if j != k]
            ev(pg, "o=>{window.__peers=o.map(x=>Object.assign(x,{updatedAt:Date.now()}));}", others)
        pgs[0].wait_for_timeout(300)


def ban(pg): return ev(pg, "(()=>{const e=document.getElementById('sync-ban');return e&&!e.hidden?e.innerText:''})()", default='') or ''
def ban_cls(pg): return ev(pg, "(()=>{const e=document.getElementById('sync-ban');return e&&!e.hidden?e.className:''})()", default='') or ''
def toasts(pg): return ' | '.join(ev(pg, "[...document.querySelectorAll('#toasts .toast span')].map(x=>x.textContent)", default=[]) or [])
def toast_kinds(pg): return ev(pg, "[...document.querySelectorAll('#toasts .toast')].map(x=>x.className+' :: '+x.innerText)", default=[]) or []
def item(pg, iid): return ev(pg, "id=>window.__co.store().budgets[0].versions.at(-1).items.find(i=>i.id===id)", iid)
def items_of(path): return {i['id']: i for i in store_of(open(path, encoding='utf-8').read())['budgets'][0]['versions'][-1]['items']}
