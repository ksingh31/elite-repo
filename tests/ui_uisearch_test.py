"""UI batch "uisearch" (Dec 14 retest, Part 3): UI1 search that takes you to the box and highlights it, UI14 search and
filter empty states. usage: python3 tests/ui_uisearch_test.py [app.html]
Each section prints its id. Run it against the app before the batch to see the checks it adds fail.
UI1   budget search and Find: Enter / Down / Shift+Enter / Up and Next / Previous go to the exact box (amount cell,
      line row, category row, invoice / payment card or Activity row), one mark at a time, "3 of 7", the mark stays after
      clicks and redraws until a new search or Esc, focus moves to the marked box with an aria-live "Match 3 of 7, ...",
      phones open the folded line and its category, "/" and Ctrl+F put the cursor in search (not while typing in a
      field), the last 5 searches under the box (this device only, never in the team data), Find results grouped by
      type with the typed words in bold. 375 / 390 / 768 / 1300, light + dark, no sideways scroll, taps >= 44 px.
UI14  "No lines match 'roofng'. Did you mean Roofing?" in the budget search, Find and the invoices and payments window
      search; an empty filter says why and offers Show all lines / Search all lines."""
import sys, os, json
from playwright.sync_api import sync_playwright
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import paths
APP = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else paths.APP)
SHOTS = os.path.join(paths.OUT, 'ui_uisearch'); os.makedirs(SHOTS, exist_ok=True)
OK = BAD = 0
def ck(c, msg, extra=''):
    global OK, BAD
    if c: OK += 1; print('ok   ' + msg)
    else: BAD += 1; print('FAIL ' + msg + (('  ' + str(extra)[:300]) if extra != '' else ''))
def sec(t): print('\n== ' + t, flush=True)
def S(pg, js, a=None):
    try: return pg.evaluate(js, a) if a is not None else pg.evaluate(js)
    except Exception as e: return 'ERR ' + str(e)[:200]
MARKED = "()=>[...document.querySelectorAll('.hl-mark')].map(e=>e.tagName+'|'+(e.dataset.iid||e.dataset.pbi||e.dataset.pbp||(e.closest('tr')||{dataset:{}}).dataset.iid||e.id||''))"
FOCUS_ON_MARK = "()=>{const m=document.querySelector('.hl-mark');return !!m&&document.activeElement===m}"
LIVE = "(document.getElementById('sx-live')||{}).textContent||''"
BAR = "(()=>{const b=document.getElementById('sx-bar');return b&&!b.hidden&&b.getClientRects().length?b.querySelector('.sx-c').textContent:''})()"
INVIEW = """()=>{const e=document.querySelector('.hl-mark');if(!e)return false;const r=e.getBoundingClientRect();return r.height>0&&r.top>=-2&&r.top<innerHeight-40}"""
# controls the bar still covers once the page (or the open window) is scrolled to the end
COVERED = """()=>{const bar=document.getElementById('sx-bar');if(!bar||bar.hidden)return ['no bar'];const b=bar.getBoundingClientRect();
  const m=document.querySelector('.modal:not([hidden])'),box=m&&m.querySelector('.mbox');
  if(box)box.scrollTop=box.scrollHeight;else window.scrollTo(0,document.documentElement.scrollHeight);
  bar.style.visibility='hidden';const out=[];
  document.querySelectorAll('button,input,select,textarea,a[href]').forEach(e=>{if(e.closest('#sx-bar,#fdbox,#nhbox,#toasts,#tcpbar,#tcbulk,#hbar,header'))return;if(m&&!m.contains(e))return;
    const r=e.getBoundingClientRect();if(!r.width||!r.height)return;const top=Math.max(r.top,b.top+1),bot=Math.min(r.bottom,b.bottom-1);if(bot<=top||r.right<=b.left||r.left>=b.right)return;
    const x=Math.min(Math.max(r.left+r.width/2,b.left+1),b.right-1),y=(top+bot)/2,h=document.elementFromPoint(x,y);
    if(h&&(h===e||e.contains(h)))out.push((e.className||e.tagName)+' '+(e.textContent||e.value||'').trim().slice(0,20));});
  bar.style.visibility='';return out;}"""
MARKBG = """()=>{const t=document.querySelector('#gt-t tr.bitem.hl-mark');if(!t)return null;return [getComputedStyle(t).backgroundColor,getComputedStyle(t,'::after').backgroundColor]}"""
NOHSCROLL = "document.documentElement.scrollWidth<=innerWidth+1"
SMALL = """sel=>[...document.querySelectorAll(sel)].filter(e=>{const r=e.getBoundingClientRect();return r.width&&r.height&&(r.height<43.5||r.width<43.5)}).map(e=>e.className+' '+e.textContent.trim().slice(0,20))"""
CONTRAST = """sel=>{const e=document.querySelector(sel);if(!e)return null;const L=c=>{const m=c.match(/[\\d.]+/g).map(Number);const f=x=>{x/=255;return x<=0.03928?x/12.92:Math.pow((x+0.055)/1.055,2.4)};return 0.2126*f(m[0])+0.7152*f(m[1])+0.0722*f(m[2]);};
  const bg=x=>{for(let n=x;n;n=n.parentElement){const c=getComputedStyle(n).backgroundColor;if(c&&!/rgba\\(.*,\\s*0\\)$/.test(c)&&c!=='transparent')return c;}return 'rgb(255,255,255)'};
  const a=L(getComputedStyle(e).color),b=L(bg(e));return (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);}"""

with sync_playwright() as p:
    br = p.chromium.launch(); errs = []
    def ctx(w=1300, h=850, dark=False):
        c = br.new_context(viewport={'width': w, 'height': h}, color_scheme='dark' if dark else 'light')
        c.add_init_script(paths.INIT)
        c.add_init_script("try{localStorage.setItem('ec-theme','%s')}catch(e){}" % ('dark' if dark else 'light'))
        return c
    def page(c, h='#budget', wait=1100):
        pg = c.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)[:200]))
        pg.on('dialog', lambda d: d.accept() if d.type == 'beforeunload' else d.dismiss())
        pg.goto('file://' + APP + h); pg.wait_for_timeout(wait); return pg
    def bs(pg, q):
        pg.fill('#bs-q', q); pg.wait_for_timeout(300)

    # =============================== UI1 budget search ===============================
    sec('UI1 budget search goes to the exact box, "3 of 7", Next / Previous, focus, announcement')
    for w, dark in ((1300, False), (768, False), (390, True), (375, False)):
        tag = '%d %s' % (w, 'dark' if dark else 'light')
        c = ctx(w, 850, dark); pg = page(c)
        # amount: the Budget amount box of Framing (59,250) is marked, not the whole row
        bs(pg, '59250'); pg.keyboard.press('Enter'); pg.wait_for_timeout(700)
        got = S(pg, "()=>{const e=document.querySelector('.hl-mark');return e?e.tagName+'.'+[...e.classList].join('.')+'|'+e.closest('tr').dataset.iid:null}")
        ck(isinstance(got, str) and got.startswith('TD.') and 'c-amt' in got and got.endswith('|i14'), tag + ': UI1 Enter marks the amount cell of the matching line', got)
        ck(S(pg, FOCUS_ON_MARK) is True, tag + ': UI1 focus moves to the marked box')
        pg.wait_for_timeout(200)
        ck(S(pg, LIVE) == 'Match 1 of 1, Framing amount', tag + ': UI1 screen readers hear "Match 1 of 1, Framing amount"', S(pg, LIVE))
        ck(S(pg, BAR) == '1 of 1', tag + ': UI1 the bar shows "1 of 1"', S(pg, BAR))
        ck(S(pg, INVIEW) is True, tag + ': UI1 the marked box is on screen')
        if w < 600: ck(S(pg, "document.querySelector('#gt-t tr.bitem[data-iid=\"i14\"]').classList.contains('mb-x')") is True, tag + ': UI1 phones: the folded line is opened')
        pg.screenshot(path=os.path.join(SHOTS, 'ui1-amt-%d-%s.png' % (w, 'dark' if dark else 'light')))
        # several matches: Enter / Down next, Shift+Enter / Up previous, one mark at a time; invoices open the window
        bs(pg, 'roofing')
        L = S(pg, "__bs.matches()")
        ck(isinstance(L, list) and len(L) >= 3 and L[0]['id'] == 'line:i17', tag + ': UI1 (setup) matches for "roofing" in table order', L)
        if not isinstance(L, list) or len(L) < 3: errs += pg.errs; c.close(); continue
        n = len(L)
        pg.keyboard.press('Enter'); pg.wait_for_timeout(800)
        ck(S(pg, MARKED) == ['TR|i17'], tag + ': UI1 Enter goes to the first match (the Roofing line row)', S(pg, MARKED))
        ck(S(pg, BAR) == '1 of %d' % n and S(pg, LIVE) == 'Match 1 of %d, Roofing line' % n, tag + ': UI1 "1 of %d" and the announcement' % n, (S(pg, BAR), S(pg, LIVE)))
        mk = '(74, 59, 5)' if dark else '(255, 243, 176)'
        bg = S(pg, MARKBG)
        ck(isinstance(bg, list) and all(mk in x for x in (bg if w < 600 else bg[:1])), tag + ': UI1 the marked line (and its card on phones) is filled with the mark colour', bg)
        for sel in ('.mb-ln', '.gt-nm span', 'td.c-amt'):
            cr = S(pg, CONTRAST, '#gt-t tr.bitem.hl-mark ' + sel) if w < 600 or sel != '.mb-ln' else 5
            ck(cr is None or (isinstance(cr, (int, float)) and cr >= 4.5), tag + ': UI1 text on the mark is readable (%s %.1f)' % (sel, cr or 0), cr)
        bar_r = S(pg, "(()=>{const b=document.getElementById('sx-bar').getBoundingClientRect(),m=document.querySelector('.hl-mark').getBoundingClientRect();return m.top<b.top-4})()")
        ck(bar_r is True, tag + ': UI1 the marked box starts above the bar')
        cov = S(pg, COVERED)
        ck(cov == [], tag + ': UI1 scrolled to the end, nothing on the page is under the bar', cov)
        S(pg, "document.querySelector('.hl-mark').scrollIntoView({block:'center'})"); S(pg, "document.querySelector('.hl-mark').focus()")
        # the keys work on the marked box itself (focus moved there)
        pg.keyboard.press('ArrowDown'); pg.wait_for_timeout(1300)
        second = L[1]['id']; kind, eid = second.split(':', 1)
        ck(S(pg, "!document.getElementById('pmodal').hidden") is (kind in ('inv', 'pay')), tag + ': UI1 Down goes to match 2 (%s)' % second)
        ck(S(pg, MARKED) == ['DIV|' + eid] if kind in ('inv', 'pay') else True, tag + ': UI1 only that %s is marked in the window' % ('invoice' if kind == 'inv' else 'payment'), S(pg, MARKED))
        ck(S(pg, INVIEW) is True and S(pg, FOCUS_ON_MARK) is True, tag + ': UI1 it is scrolled into view and has focus')
        ck(S(pg, BAR) == '2 of %d' % n, tag + ': UI1 the bar shows "2 of %d"' % n, S(pg, BAR))
        view = S(pg, "()=>document.querySelector('#pmodal .mio-row.hl-mark')?'activity':document.querySelector('#pmodal .icard.hl-mark,#pmodal .pb-pr.hl-mark')?'cards':'none'")
        ck(view == ('activity' if w < 640 else 'cards'), tag + ': UI1 the invoice / payment showing is marked (%s)' % view)
        pg.screenshot(path=os.path.join(SHOTS, 'ui1-inv-%d-%s.png' % (w, 'dark' if dark else 'light')))
        ck(S(pg, NOHSCROLL) is True, tag + ': UI1 no sideways scroll with the window and the bar')
        ck(S(pg, SMALL, '#sx-bar button') == [], tag + ': UI1 Previous / Next / close are >= 44 px', S(pg, SMALL, '#sx-bar button'))
        if kind in ('inv', 'pay'):
            cov = S(pg, COVERED)
            ck(cov == [], tag + ': UI1 scrolled to the end, nothing in Invoices and payments is under the bar', cov)
            S(pg, "document.querySelector('.hl-mark').scrollIntoView({block:'center'})"); S(pg, "document.querySelector('.hl-mark').focus()")
        # Next button, then Shift+Enter and Up go back
        pg.click('#sx-bar [data-sx=next]'); pg.wait_for_timeout(1300)
        ck(S(pg, BAR) == '3 of %d' % n and len(S(pg, MARKED)) == 1, tag + ': UI1 the Next button goes to match 3, still one mark', (S(pg, BAR), S(pg, MARKED)))
        pg.keyboard.press('Shift+Enter'); pg.wait_for_timeout(1300)
        ck(S(pg, BAR) == '2 of %d' % n and S(pg, MARKED) == ['DIV|' + eid], tag + ': UI1 Shift+Enter goes back to match 2', (S(pg, BAR), S(pg, MARKED)))
        pg.keyboard.press('ArrowUp'); pg.wait_for_timeout(1300)
        ck(S(pg, BAR) == '1 of %d' % n and S(pg, MARKED) == ['TR|i17'] and S(pg, "document.getElementById('pmodal').hidden") is True, tag + ': UI1 Up goes back to the line (the window closes)', (S(pg, BAR), S(pg, MARKED)))
        pg.keyboard.press('ArrowUp'); pg.wait_for_timeout(1300)
        ck(S(pg, BAR) == '%d of %d' % (n, n), tag + ': UI1 Up from the first match goes round to the last', S(pg, BAR))
        pg.click('#sx-bar [data-sx=next]'); pg.wait_for_timeout(1300)
        # the mark stays after a click elsewhere and a redraw
        pg.mouse.click(w - 5, 300); pg.wait_for_timeout(200)
        S(pg, "renderBudget()"); pg.wait_for_timeout(300)
        ck(S(pg, MARKED) == ['TR|i17'], tag + ': UI1 the mark stays after a click elsewhere and a redraw', S(pg, MARKED))
        # Esc clears the mark and the bar
        pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        ck(S(pg, MARKED) == [] and S(pg, BAR) == '', tag + ': UI1 Esc removes the mark and the bar')
        # a new search clears the old mark
        pg.focus('#bs-q'); pg.keyboard.press('Enter'); pg.wait_for_timeout(800)
        bs(pg, 'roofin')
        ck(S(pg, MARKED) == [] and S(pg, BAR) == '', tag + ': UI1 a new search clears the old mark and count')
        # phones: a match in a closed category opens the category and the line
        if w < 600:
            bs(pg, 'Kitchen cabinets')
            S(pg, "()=>{const b=document.querySelector('#gt-t .catbtn[data-cat=\"Interior finishes\"]');if(b&&b.getAttribute('aria-expanded')==='true')b.click()}"); pg.wait_for_timeout(300)
            ck(S(pg, "document.querySelector('#gt-t tr.bitem[data-iid=\"i30\"]')") is None, tag + ': UI1 (setup) Kitchen cabinets is in a closed category')
            pg.focus('#bs-q'); pg.keyboard.press('Enter'); pg.wait_for_timeout(900)
            ck(S(pg, MARKED) == ['TR|i30'] and S(pg, "document.querySelector('#gt-t tr.bitem[data-iid=\"i30\"]').classList.contains('mb-x')") is True,
               tag + ': UI1 phones: the category and the folded line open for the match', S(pg, MARKED))
            pg.screenshot(path=os.path.join(SHOTS, 'ui1-line-%d-%s.png' % (w, 'dark' if dark else 'light')))
        errs += pg.errs; c.close()

    # =============================== UI1 shortcuts and recent searches ===============================
    sec('UI1 "/" and Ctrl+F, recent searches (this device only)')
    c = ctx(1300); pg = page(c)
    S(pg, "document.activeElement.blur()"); pg.keyboard.press('Control+f'); pg.wait_for_timeout(200)
    ck(S(pg, "document.activeElement.id") == 'bs-q', 'UI1 Ctrl+F on Job budget puts the cursor in the budget search')
    S(pg, "document.activeElement.blur()"); pg.keyboard.press('/'); pg.wait_for_timeout(200)
    ck(S(pg, "document.activeElement.id") == 'bs-q', 'UI1 "/" too')
    # not while typing in a field
    pg.click('#gt-t tr.bitem[data-iid="i14"] td.c-amt input'); pg.wait_for_timeout(100)
    prevented = S(pg, "()=>{const e=new KeyboardEvent('keydown',{key:'f',ctrlKey:true,bubbles:true,cancelable:true});document.activeElement.dispatchEvent(e);return e.defaultPrevented}")
    ck(prevented is False and S(pg, "document.activeElement.dataset.b") == 'item:i14:amt', 'UI1 Ctrl+F is left alone while typing in a box')
    pg.keyboard.press('/'); pg.wait_for_timeout(100)
    ck(S(pg, "document.activeElement.dataset.b") == 'item:i14:amt', 'UI1 "/" types in a box as usual')
    S(pg, "()=>{const i=document.activeElement;i.value=i.defaultValue;i.blur()}")
    # Ctrl+F on another page opens Find; in the budget search it opens Find with the same words
    pg.goto('file://' + APP + '#home'); pg.wait_for_timeout(900)
    pg.keyboard.press('Control+f'); pg.wait_for_timeout(300)
    ck(S(pg, "document.activeElement.id") == 'fd-q', 'UI1 Ctrl+F on other pages opens Find')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
    # recent searches: the last 5, newest first, no repeats; under the box when it is empty
    pg.goto('file://' + APP + '#budget'); pg.wait_for_timeout(900)
    for q in ('Paint', 'Stone', 'Roofing', 'Tiles', 'Mantel', 'Plumber', 'paint'):
        bs(pg, q); pg.focus('#bs-q'); pg.keyboard.press('Enter'); pg.wait_for_timeout(500)
        if S(pg, "!document.getElementById('pmodal').hidden"): S(pg, "requestClose('pmodal')"); pg.wait_for_timeout(200)
    rec = S(pg, "__sx.rec()")
    ck(rec == ['paint', 'Plumber', 'Mantel', 'Tiles', 'Roofing'], 'UI1 the last 5 searches are kept, newest first, no repeats', rec)
    bs(pg, ''); S(pg, "document.activeElement.blur()"); pg.click('#bs-q'); pg.wait_for_timeout(200)
    shown = S(pg, "[...document.querySelectorAll('#bs-rec:not([hidden]) .bs-recb')].map(b=>b.textContent)")
    ck(shown == rec, 'UI1 they show under the empty budget search box', shown)
    ck(S(pg, SMALL, '#bs-rec .bs-recb') == [], 'UI1 recent searches are >= 44 px tall')
    pg.screenshot(path=os.path.join(SHOTS, 'ui1-recent-1300-light.png'))
    pg.keyboard.press('ArrowDown'); pg.wait_for_timeout(100)
    ck(S(pg, "document.activeElement.textContent") == 'paint', 'UI1 Down moves into the list')
    pg.keyboard.press('Enter'); pg.wait_for_timeout(300)
    ck(S(pg, "__bs.q()") == 'paint' and S(pg, "document.activeElement.id") == 'bs-q', 'UI1 picking one runs that search')
    ck(S(pg, "!JSON.stringify(window.__co.store()).includes('ec-recent-search')&&!('recent' in window.__co.store())") is True and S(pg, "localStorage.getItem('ec-recent-search')") is not None,
       'UI1 recent searches are kept on this device only, never in the team data')
    errs += pg.errs; c.close()

    # =============================== UI1 Find ===============================
    sec('UI1 Find: grouped by type, words in bold, Enter / Down / Up, Invoices and payments opened with the match marked')
    for w, dark in ((1300, False), (390, False), (390, True)):
        tag = '%d %s' % (w, 'dark' if dark else 'light')
        c = ctx(w, 850, dark); pg = page(c, '#home')
        S(pg, "window.__fd.open()"); pg.wait_for_timeout(200)
        pg.fill('#fd-q', 'framing'); pg.wait_for_timeout(350)
        heads = S(pg, "[...document.querySelectorAll('#fdbox .fd-gh>span:first-child')].map(e=>e.textContent)")
        ck(heads[:1] == ['Budget lines'] and 'Invoices' in heads and 'Vendors' in heads, tag + ': UI1 results grouped by type (the Framing line first)', heads)
        bold = S(pg, "[...document.querySelectorAll('#fdbox strong.fd-w')].map(e=>e.textContent.toLowerCase())")
        ck(len(bold) > 3 and all(b == 'framing' for b in bold), tag + ': UI1 the typed words are in bold', bold[:5])
        cr = S(pg, CONTRAST, '#fdbox strong.fd-w')
        ck(isinstance(cr, (int, float)) and cr >= 4.5, tag + ': UI1 bold words are readable (contrast %.1f)' % (cr or 0))
        ck(S(pg, SMALL, '#fdbox .fd-hit') == [], tag + ': UI1 results are >= 44 px')
        pg.screenshot(path=os.path.join(SHOTS, 'ui1-find-%d-%s.png' % (w, 'dark' if dark else 'light')))
        n = S(pg, "window.__fd.state().all.length")
        if not isinstance(n, int): n = -1
        pg.keyboard.press('Enter'); pg.wait_for_timeout(1300)
        ck(S(pg, MARKED) == ['TR|i14'] and S(pg, FOCUS_ON_MARK) is True, tag + ': UI1 Enter goes to the first match, marked, with focus', S(pg, MARKED))
        ck(S(pg, LIVE) == 'Match 1 of %d, Budget line Framing' % n and S(pg, BAR) == '1 of %d' % n, tag + ': UI1 "1 of %d" and the announcement' % n, (S(pg, LIVE), S(pg, BAR)))
        if w < 600: ck(S(pg, "document.querySelector('#gt-t tr.bitem[data-iid=\"i14\"]').classList.contains('mb-x')") is True, tag + ': UI1 phones: the line is opened')
        else: ck('Match 1 of' in (S(pg, "document.querySelector('#fdbox .fd-sum').textContent") or ''), tag + ': UI1 the Find box says "Match 1 of %d"' % n)
        pg.keyboard.press('ArrowDown'); pg.wait_for_timeout(1300)
        ck(S(pg, BAR) == '2 of %d' % n and len(S(pg, MARKED)) == 1, tag + ': UI1 Down goes to the next match', (S(pg, BAR), S(pg, MARKED)))
        pg.keyboard.press('ArrowUp'); pg.wait_for_timeout(1300)
        ck(S(pg, BAR) == '1 of %d' % n and S(pg, MARKED) == ['TR|i14'], tag + ': UI1 Up goes back', (S(pg, BAR), S(pg, MARKED)))
        # click an invoice result: the invoices and payments window opens with it marked and in view
        if not S(pg, "window.__fd.state().open"): S(pg, "window.__fd.open()"); pg.wait_for_timeout(200)
        pg.fill('#fd-q', 'QOZ66-H346674'); pg.wait_for_timeout(300)
        pg.click('#fdbox .fd-hit >> nth=0'); pg.wait_for_timeout(1400)
        ck(S(pg, "!document.getElementById('pmodal').hidden") is True and S(pg, MARKED) == ['DIV|v0364'], tag + ': UI1 an invoice result opens Invoices and payments with it marked', S(pg, MARKED))
        ck(S(pg, INVIEW) is True and S(pg, FOCUS_ON_MARK) is True, tag + ': UI1 scrolled into view, focus on it')
        ck(S(pg, NOHSCROLL) is True, tag + ': UI1 no sideways scroll')
        pg.screenshot(path=os.path.join(SHOTS, 'ui1-findinv-%d-%s.png' % (w, 'dark' if dark else 'light')))
        pg.keyboard.press('Escape'); pg.wait_for_timeout(300)
        ck(S(pg, MARKED) == [] and S(pg, BAR) == '', tag + ': UI1 Esc clears the mark and the count')
        # recent searches in Find
        S(pg, "window.__fd.open()"); pg.wait_for_timeout(200); pg.fill('#fd-q', ''); pg.wait_for_timeout(200)
        rec = S(pg, "[...document.querySelectorAll('#fdbox .fd-recb')].map(e=>e.textContent)")
        ck(rec[:2] == ['QOZ66-H346674', 'framing'], tag + ': UI1 Find lists the recent searches', rec)
        ck(S(pg, SMALL, '#fdbox .fd-recb,#fdbox .fd-recx') == [], tag + ': UI1 recent search buttons >= 44 px')
        errs += pg.errs; c.close()

    # =============================== UI14 ===============================
    sec('UI14 empty search / filter: say why and what to do')
    for w, dark in ((1300, False), (390, True)):
        tag = '%d %s' % (w, 'dark' if dark else 'light')
        c = ctx(w, 850, dark); pg = page(c)
        bs(pg, 'roofng')
        t = S(pg, "(document.querySelector('.bs-none')||{}).textContent||''")
        ck('No lines match “roofng”.' in t and 'Did you mean Roofing?' in t, tag + ': UI14 "No lines match “roofng”. Did you mean Roofing?"', t)
        ck(S(pg, SMALL, '.bs-none button') == [], tag + ': UI14 the buttons are >= 44 px')
        ck(S(pg, NOHSCROLL) is True, tag + ': UI14 no sideways scroll')
        pg.screenshot(path=os.path.join(SHOTS, 'ui14-bs-%d-%s.png' % (w, 'dark' if dark else 'light')))
        pg.click('.bs-none .bs-dym'); pg.wait_for_timeout(300)
        ck(S(pg, "__bs.q()") == 'roofing' and S(pg, "__bs.counts().n") > 0 and S(pg, "document.activeElement.id") == 'bs-q', tag + ': UI14 tapping Roofing searches for it')
        # a word that is only on lines the filter hides: Search all lines
        FLT = lambda f: S(pg, "f=>document.querySelector('#v-budget [data-act=b-flt][data-f=\"'+f+'\"]').click()", f)
        FLT('over'); pg.wait_for_timeout(200)
        name = S(pg, "()=>{const v=window.__gt.cur();for(const i of v.items){if(!i.name||i.name.length<5)continue;const F=f=>document.querySelector('#v-budget [data-act=b-flt][data-f=\"'+f+'\"]').click();window.__bs.set(i.name);if(window.__bs.counts().n)continue;F('');window.__bs.set(i.name);const n=window.__bs.counts().n;F('over');window.__bs.set('');if(n)return i.name;}return null}")
        bs(pg, name)
        t = S(pg, "(document.querySelector('.bs-none')||{}).textContent||''")
        ck(('No lines match “%s” in Over budget.' % name) in t and S(pg, "!!document.querySelector('.bs-none [data-act=bs-allf]')") is True, tag + ': UI14 a filter that hides the match says so and offers Search all lines', t)
        pg.click('.bs-none [data-act=bs-allf]'); pg.wait_for_timeout(300)
        ck(S(pg, "(document.querySelector('#v-budget [data-act=b-flt][aria-pressed=true]')||{dataset:{}}).dataset.f") == '' and S(pg, "__bs.counts().n") > 0, tag + ': UI14 Search all lines keeps the search and shows the match')
        # a filter with nothing in it (no search): why, and Show all lines
        bs(pg, '')
        FLT('nob'); pg.wait_for_timeout(200)
        S(pg, "()=>{const v=window.__gt.cur();window.__keep=v.items.map(i=>[i.id,i.amt]);v.items.forEach(i=>{if(!(+i.amt))i.amt=1;});renderBudget()}"); pg.wait_for_timeout(300)
        t = S(pg, "(document.querySelector('.bs-fnone')||{}).textContent||''")
        ck('Every line has a budget amount.' in t and 'Show all lines' in t, tag + ': UI14 an empty filter says why and offers Show all lines', t)
        S(pg, "(document.querySelector('.bs-fnone')||document.body).scrollIntoView({block:'center'})")
        pg.screenshot(path=os.path.join(SHOTS, 'ui14-filter-%d-%s.png' % (w, 'dark' if dark else 'light')))
        pg.click('.bs-fnone [data-act=bs-allf]'); pg.wait_for_timeout(300)
        ck(S(pg, "(document.querySelector('#v-budget [data-act=b-flt][aria-pressed=true]')||{dataset:{}}).dataset.f") == '' and S(pg, "document.querySelectorAll('#gt-t tr.cat').length") > 0, tag + ': UI14 Show all lines brings the lines back')
        S(pg, "()=>{const v=window.__gt.cur();const M=new Map(window.__keep);v.items.forEach(i=>{if(M.has(i.id))i.amt=M.get(i.id);});renderBudget()}")
        # Find
        S(pg, "window.__fd.open()"); pg.wait_for_timeout(200); pg.fill('#fd-q', 'roofng'); pg.wait_for_timeout(300)
        t = S(pg, "(document.querySelector('#fdbox .fd-none')||{}).textContent||''")
        ck('No matches for “roofng”. Did you mean Roofing?' in t, tag + ': UI14 Find: "No matches for “roofng”. Did you mean Roofing?"', t)
        pg.screenshot(path=os.path.join(SHOTS, 'ui14-find-%d-%s.png' % (w, 'dark' if dark else 'light')))
        pg.click('#fdbox .fd-dym'); pg.wait_for_timeout(300)
        ck(S(pg, "document.getElementById('fd-q').value") == 'Roofing' and S(pg, "document.querySelectorAll('#fdbox .fd-hit').length") > 0, tag + ': UI14 tapping it searches for Roofing')
        pg.keyboard.press('Escape'); pg.wait_for_timeout(200)
        # the invoices and payments window search
        S(pg, "openPay('i13')"); pg.wait_for_timeout(400)
        vend = S(pg, "window.__gt.cur().items.find(i=>i.id==='i13').invs.map(v=>v.vendor).find(v=>v&&v.split(' ')[0].length>=6)")
        typo = vend.split(' ')[0][:-2] + vend.split(' ')[0][-1] if vend else 'zz'
        pg.fill('#pq', typo); pg.wait_for_timeout(400)
        t = S(pg, "(document.querySelector('#pbody .bs-pqhost')||{}).textContent||''")
        ck(('Nothing matches' in t or 'No invoices match' in t) and 'Did you mean %s?' % vend.split(' ')[0] in t and 'Clear search' in t, tag + ': UI14 window search: "Did you mean %s?" and Clear search' % vend.split(' ')[0], t)
        b = pg.locator('#pbody .bs-pqhost .bs-dym')
        if b.count(): b.click(); pg.wait_for_timeout(300)
        ck(S(pg, "document.querySelectorAll('#pbody .mio-row,#pbody .icard').length") > 0 and not S(pg, "!!document.querySelector('#pbody .bs-pqhost')"), tag + ': UI14 tapping it shows the matches')
        errs += pg.errs; c.close()
    br.close()

ck(not errs, 'no page errors', errs[:5])
print('\nui_uisearch: %d ok, %d failed' % (OK, BAD))
print('ui_uisearch: ' + ('ALL PASSED' if not BAD else '%d FAILED' % BAD))
sys.exit(1 if BAD else 0)
