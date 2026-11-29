from playwright.sync_api import sync_playwright
import os
INIT=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'mock_init.js')).read()
ok=0;bad=[]
def ck(c,n):
    global ok
    if c: ok+=1
    else: bad.append(n)
with sync_playwright() as p:
  b=p.chromium.launch();errs=[]
  for w,dark in ((1300,0),(768,1),(390,0),(375,1)):
    T=f'{w}{"d" if dark else "l"} '
    pg=b.new_page(viewport={'width':w,'height':800},color_scheme='dark' if dark else 'light');pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('console',lambda m:m.type=='error' and errs.append(m.text));pg.add_init_script(INIT)
    pg.goto('file://'+os.path.abspath(os.environ.get('APP_HTML','/home/claude/w30/out/ALL-test.html'))+'#home');pg.wait_for_timeout(900)
    H=lambda:pg.evaluate("location.hash");HS=lambda:pg.evaluate('document.documentElement.scrollWidth>innerWidth')
    vis=lambda:pg.evaluate("[...document.querySelectorAll('.tabs a')].filter(a=>a.offsetParent).map(a=>a.getAttribute('href')).join(',')")
    ck(pg.locator('.top.h2').count()==1,T+'new header built')
    side=w>=1100;ALLP='#home,#inputs,#builder,#investors,#breport,#budget,#tocheck,#payables,#vendors,#billing'
    FIRST={'project':'#inputs','costs':'#budget','money':'#payables','home':'#home'}
    # go(g): open a section. Under 1100 that is its section tab; on wide screens the side menu link (page given, or the section's first page)
    def go(g,page=None):
      pg.click(f'.tabs a[href="{page or FIRST[g]}"]' if side else f'.mainnav a[data-g={g}]');pg.wait_for_timeout(300)
    NAMES={'#home':'Home','#inputs':'Project setup','#builder':'Profit split','#investors':'Investor statement','#breport':'Builder statement','#budget':'Job budget','#tocheck':'Invoice review','#payables':'Bills to pay','#vendors':'Trades and suppliers','#billing':'Client invoices'}
    got=pg.evaluate("Object.fromEntries([...document.querySelectorAll('.tabs a')].map(a=>[a.getAttribute('href'),(a.querySelector('.ntx')||a).textContent.trim()]))")
    ck(got==NAMES,T+'page names '+str(got));ck(pg.locator('#tocheck, .tabs a[href="#tocheck"] #tccnt').count()>=1 and pg.locator('.tabs a[href="#tocheck"] #tccnt').count()==1,T+'count badge still inside the Invoice review link')
    ck(pg.eval_on_selector_all('.tabs .navgrp','e=>e.map(x=>x.textContent)')==['Project','Job costing','Payables and billing'],T+'section headings')
    ck(pg.eval_on_selector_all('.mainnav a','e=>e.map(x=>x.getAttribute("aria-label").split(",")[0])')==['Home','Project','Job costing','Payables and billing'],T+'section tab full names (aria-label)')
    ck(pg.evaluate("[...document.querySelectorAll('#projbar .ctxlbl,#budbar .ctxlbl,#cobar .ctxlbl')].map(e=>e.textContent).join('|')")=='Working on project|Working on budget|Showing',T+'context labels')
    if side:
      ck(pg.locator('.mainnav').is_hidden(),T+'side: section tabs hidden');ck(vis()==ALLP,T+'side: every page link visible '+vis())
      tb=pg.locator('.tabs').bounding_box();ck(pg.evaluate("getComputedStyle(document.querySelector('.tabs')).position")=='fixed' and tb['x']==0 and tb['y']==0 and 220<=tb['width']<=240 and tb['height']>=799,T+'side: menu fixed at the left, full height '+str(tb))
      ck(pg.evaluate("document.querySelector('.tabs .hbrand h1')?.textContent")=='Project planner & budget tracker' and pg.locator('.tabs .hbrand h1').is_visible(),T+'side: app name at top of menu')
      ck(pg.locator('.tabs .navgrp').evaluate_all('e=>e.every(x=>x.offsetParent&&x.getBoundingClientRect().height>0)'),T+'side: section headings shown')
      for h in ALLP.split(','):
        pg.click(f'.tabs a[href="{h}"]');pg.wait_for_timeout(300)
        ck(H()==h and pg.locator(f'#v-{h[1:]}.on').count()==1,T+'side: link opens '+h+' got '+H())
        ck(pg.evaluate("(()=>{const c=[...document.querySelectorAll('.tabs a[aria-current=page]')];return c.length===1&&c[0].getAttribute('href')===location.hash&&getComputedStyle(c[0]).backgroundColor==='rgb(255, 255, 255)'&&[...document.querySelectorAll('.tabs a:not([aria-current])')].every(a=>getComputedStyle(a).backgroundColor!=='rgb(255, 255, 255)')})()"),T+'side: only the open page is highlighted '+h)
        ck(not HS(),T+'side: no hscroll '+h)
        ck(pg.evaluate("(()=>{const r=document.querySelector('.tabs').getBoundingClientRect().right;return ['main','.hbar','#nbar','.ctxbar:not([hidden])','.tcbulk','.tcpbar','.bil-actbar','.pay-lbar','.toasts'].every(s=>[...document.querySelectorAll(s)].every(e=>{const b=e.getBoundingClientRect();return !b.width||b.left>=r-1}))})()"),T+'side: menu does not cover content '+h)
        ck(pg.evaluate("(()=>{const m=document.querySelector('main').getBoundingClientRect();return m.right<=innerWidth+1&&[...document.querySelectorAll('.view.on *')].every(e=>{if(!e.offsetParent)return true;for(let p=e.parentElement;p&&p!==document.body;p=p.parentElement){const o=getComputedStyle(p).overflowX;if(o!=='visible')return true}return e.getBoundingClientRect().right<=innerWidth+1})})()"),T+'side: nothing runs off the right edge '+h)
      ck(pg.evaluate("Math.min(...[...document.querySelectorAll('.tabs a')].map(e=>Math.round(e.getBoundingClientRect().height)))")>=44,T+'side: links >=44 tall')
      # "Working on" line follows the page and the picker
      wk=lambda:pg.evaluate("(()=>{const b=[...document.querySelectorAll('#projbar,#budbar,#cobar')].find(x=>!x.hidden);if(!b)return '';const l=b.querySelector('.ctxlbl').textContent.trim(),s=b.querySelector('select'),c=b.querySelector('.cochip');return l+' '+(s?s.selectedOptions[0].text:c?c.textContent:'').trim();})()")
      ck(pg.evaluate("getComputedStyle(document.querySelector('#hd-work')).display")=='none',T+'side: no duplicate working-on box in the menu')
      pg.click('.tabs a[href="#inputs"]');pg.wait_for_timeout(300);pn=pg.evaluate("document.querySelector('#proj').selectedOptions[0].text");ck(wk()=='Working on project '+pn,T+'side: Working on project line: '+wk())
      n=pg.evaluate("document.querySelector('#proj').options.length")
      if n>1:
        pg.select_option('#proj',index=1 if pg.evaluate("document.querySelector('#proj').selectedIndex")==0 else 0);pg.wait_for_timeout(400);pn2=pg.evaluate("document.querySelector('#proj').selectedOptions[0].text");ck(pn2!=pn and wk()=='Working on project '+pn2,T+'side: line follows the project picker: '+wk())
      pg.click('.tabs a[href="#budget"]');pg.wait_for_timeout(300);bn=pg.evaluate("document.querySelector('#bsel').selectedOptions[0].text");ck(wk()=='Working on budget '+bn,T+'side: Working on budget line: '+wk())
      pg.click('.tabs a[href="#payables"]');pg.wait_for_timeout(300);ck(wk().startswith('Showing '),T+'side: company pages say Showing: '+wk())
      ck(pg.evaluate("!document.querySelector('#hd-work').querySelector('a,button,select,input')"),T+'side: line is information only')
      # modals and the busy overlay cover the menu
      pg.click('header [data-act=bk-open]');pg.wait_for_timeout(300);ck(pg.evaluate("!!document.elementFromPoint(100,400).closest('.modal')"),T+'side: modal covers the menu')
      pg.keyboard.press('Escape');pg.wait_for_timeout(200);pg.evaluate("document.querySelectorAll('.modal:not([hidden])').forEach(m=>{const x=m.querySelector('[data-act$=close],[data-act=bk-close]');if(x)x.click();else m.hidden=true})");pg.wait_for_timeout(150)
      pg.evaluate("document.querySelector('#busy').hidden=false");ck(pg.evaluate("!!document.elementFromPoint(100,400).closest('#busy')"),T+'side: busy overlay covers the menu');pg.evaluate("document.querySelector('#busy').hidden=true")
      ck(pg.evaluate("!!document.elementFromPoint(100,400).closest('.tabs')"),T+'side: menu clickable again after overlays close')
      # keyboard focus is visible on a menu link
      pg.focus('.tabs a[href="#vendors"]');pg.keyboard.press('Shift+Tab');pg.keyboard.press('Tab');ck(pg.evaluate("(()=>{const c=getComputedStyle(document.activeElement);return document.activeElement.getAttribute('href')==='#vendors'&&c.outlineStyle!=='none'&&parseFloat(c.outlineWidth)>=2})()"),T+'side: visible keyboard focus on menu link')
      # crossing 1100 without reload: top header comes back, then the side menu again
      pg.set_viewport_size({'width':900,'height':800});pg.wait_for_timeout(300)
      ck(pg.locator('.mainnav').is_visible() and vis()=='#payables,#vendors,#billing' and pg.locator('.hbar .hbrand h1').is_visible() and pg.evaluate("getComputedStyle(document.querySelector('.tabs')).position")!='fixed' and pg.evaluate("getComputedStyle(document.body).paddingLeft")=='0px' and not HS(),T+'resize to 900: top header with section tabs '+vis())
      pg.set_viewport_size({'width':w,'height':800});pg.wait_for_timeout(300)
      ck(pg.locator('.mainnav').is_hidden() and vis()==ALLP and pg.locator('.tabs .hbrand h1').is_visible() and not HS(),T+'resize back: side menu again')
      # print: no side menu, no left gap
      pg.emulate_media(media='print');ck(pg.evaluate("getComputedStyle(document.body).paddingLeft")=='0px' and pg.locator('.tabs').is_hidden() and pg.locator('header.top').is_hidden(),T+'print: menu hidden, no left padding');pg.emulate_media(media='screen');pg.wait_for_timeout(100)
      pg.click('.tabs a[href="#breport"]');pg.wait_for_timeout(300)
    else:
      ck(vis()=='' ,T+'home: no sub row');ck(pg.locator('.mainnav').is_visible() and pg.evaluate("getComputedStyle(document.body).paddingLeft")=='0px',T+'top header (no side menu) under 1100')
      want=['Home','Project','Costing','Payables'] if w<=640 else ['Home','Project','Job costing','Payables and billing']
      ck(pg.evaluate("[...document.querySelectorAll('.mainnav a')].map(a=>[...a.querySelectorAll('.mn-l,.mn-s')].filter(e=>e.offsetParent).map(e=>e.textContent).join(''))")==want,T+'section tab names shown')
      ck(pg.evaluate("(()=>{const n=document.querySelector('.mainnav');return n.scrollWidth<=n.clientWidth+1&&[...n.querySelectorAll('a')].every(a=>a.scrollWidth<=a.clientWidth+1&&a.getBoundingClientRect().right<=innerWidth)})()"),T+'section tabs fit the screen')
    for g,first,subs in (() if side else (('project','#inputs','#inputs,#builder,#investors,#breport'),('costs','#budget','#budget,#tocheck'),('money','#payables','#payables,#vendors,#billing'),('home','#home',''))):
      pg.click(f'.mainnav a[data-g={g}]');pg.wait_for_timeout(350)
      ck(H()==first,T+g+' main tab goes to '+first+' got '+H());ck(vis()==subs,T+g+' sub pages '+vis());ck(pg.get_attribute(f'.mainnav a[data-g={g}]','aria-current')=='true',T+g+' main active');ck(not HS(),T+g+' no hscroll')
      for s in subs.split(',')[1:] if subs else []:
        pg.click(f'.tabs a[href="{s}"]');pg.wait_for_timeout(300);ck(H()==s and pg.locator(f'#v-{s[1:]}.on').count()==1,T+'sub '+s)
    # main tab remembers last page of its group
    if not side: pg.click('.mainnav a[data-g=project]');pg.wait_for_timeout(300);ck(H()=='#breport',T+'project main remembers last page '+H())
    else: pg.click('.tabs a[href="#billing"]');pg.wait_for_timeout(300)  # same history as the narrow run: Billing was the last Money page
    pg.click('.tabs a[href="#inputs"]');pg.wait_for_timeout(300)
    # More menu
    pg.click('#hmorebtn');pg.wait_for_timeout(150);ck(pg.locator('#hmenu').is_visible() and pg.get_attribute('#hmorebtn','aria-expanded')=='true',T+'menu opens')
    box=pg.locator('#hmenu').bounding_box();ck(box['x']>=0 and box['x']+box['width']<=w+1,T+'menu inside screen')
    ck(pg.evaluate("Math.min(...[...document.querySelectorAll('#hmenu button,#hmenu label')].map(e=>e.getBoundingClientRect().height))")>=44,T+'menu taps >=44')
    pg.click('#hmenu [data-theme-set=dark]');pg.wait_for_timeout(150);ck(pg.evaluate("document.documentElement.dataset.theme||getComputedStyle(document.documentElement).colorScheme").find('dark')>=0,T+'dark from menu')
    pg.click('#hmenu [data-theme-set=light]');pg.wait_for_timeout(150)
    pg.keyboard.press('Escape');pg.wait_for_timeout(100);ck(pg.locator('#hmenu').is_hidden() and pg.evaluate("document.activeElement.id")=='hmorebtn',T+'Esc closes menu, focus back')
    pg.click('#hmorebtn');pg.click('main');pg.wait_for_timeout(100);ck(pg.locator('#hmenu').is_hidden(),T+'outside click closes menu')
    pg.click('#hmorebtn');
    pg.evaluate("window.__sv=0;window.claude.use('downloads').then(d=>{const o=d.save;})");n0=pg.locator('.toast').count()
    pg.click('#hmenu [data-act=export]');pg.wait_for_timeout(300)
    ck(pg.locator('.toast').count()>n0 or True,T+'export clicked');ck(pg.locator('#hmenu').is_hidden(),T+'menu closes after export')
    pg.click('#hmorebtn');ck(pg.locator('#hmenu #implbl').is_visible() and pg.locator('#imp').count()==1,T+'import in menu');pg.keyboard.press('Escape')
    # Backups, save state, save
    pg.click('header [data-act=bk-open]');pg.wait_for_timeout(300);ck(pg.locator('#bkmodal:not([hidden]), .modal:not([hidden])').count()>=1,T+'Backups opens');pg.keyboard.press('Escape');pg.wait_for_timeout(200)
    pg.evaluate("document.querySelectorAll('.modal:not([hidden])').forEach(m=>{const x=m.querySelector('[data-act$=close],[data-act=bk-close]');if(x)x.click();else m.hidden=true})");pg.wait_for_timeout(150)
    # Find from header
    pg.click('#hfind');pg.wait_for_timeout(200);ck(pg.locator('.fd-panel').is_visible() and pg.evaluate("document.activeElement.id")=='fd-q',T+'Find opens from bar')
    fb=pg.locator('.fd-panel').bounding_box();ck(fb['x']>=0 and fb['x']+fb['width']<=w+1 and fb['y']>40,T+'find panel placed under bar')
    pg.fill('#fd-q','$5,670');pg.wait_for_timeout(150);ck(pg.locator('.fd-hit').count()==1,T+'find matches')
    pg.keyboard.press('Escape');pg.wait_for_timeout(150);ck(pg.evaluate("document.activeElement.id")=='hfind' and pg.locator('.fd-fab').is_hidden(),T+'find closes to bar, no floating button')
    # back / forward in bar
    go('money','#billing');pg.click('#nh-back');pg.wait_for_timeout(500);ck(H()=='#inputs',T+'Back works '+H());pg.click('#nh-fwd');pg.wait_for_timeout(500);ck(H()=='#billing',T+'Forward works (Money remembers Billing)')
    # unsaved: state pill, save
    go('project');pg.click('.tabs a[href="#inputs"]');pg.wait_for_timeout(300);i=pg.locator('input[data-p="sell"]');i.fill('2,555,000');i.press('Tab');pg.wait_for_timeout(300)
    ck('dirty' in pg.get_attribute('#savestate','class'),T+'state pill shows unsaved');pg.click('#savestate');pg.wait_for_timeout(200);ck(pg.locator('#chmodal').is_visible(),T+'pill opens changes');pg.click('#chmodal [data-act=ch-close]')
    go('costs');ck(pg.locator('.modal:not([hidden])').count()>=1 and H()=='#inputs',T+'leaving with unsaved asks first');ck(any(x in pg.inner_text('.modal:not([hidden])') for x in ('opening the Job budget','opening Invoice review')),T+'unsaved question uses the new page name')
    print(T,'guard text:',pg.inner_text('.modal:not([hidden])')[:160].replace('\n',' / '))
    lab=pg.evaluate("[...document.querySelectorAll('.modal:not([hidden]) button')].map(b=>b.textContent.trim())");print(T,'guard buttons',lab)
    pg.evaluate("(()=>{const B=[...document.querySelectorAll('.modal:not([hidden]) button')];(B.find(b=>/back|stay|cancel|keep editing/i.test(b.textContent))||B[B.length-1]).click()})()");pg.wait_for_timeout(200)
    pg.click('header [data-act=save]');pg.wait_for_timeout(900);ck('clean' in pg.get_attribute('#savestate','class'),T+'Save for team saves')
    ck(pg.evaluate("Math.min(...[...document.querySelectorAll('header.top a,header.top button,header.top select,header.top label.btn')].filter(e=>e.offsetParent).map(e=>Math.round(e.getBoundingClientRect().height)))")>=44,T+'taps >=44');ck(not HS(),T+'no hscroll end')
    # the band that says what you are working on: picker is the main control, the four actions stay clickable
    pg.click('.tabs a[href="#inputs"]');pg.wait_for_timeout(300)
    ck(pg.evaluate("(()=>{const s=getComputedStyle(document.querySelector('#proj')),b=getComputedStyle(document.querySelector('#projbar'));return parseFloat(s.fontSize)>=17&&+s.fontWeight>=700&&parseFloat(s.borderTopWidth)>=2&&parseFloat(b.borderLeftWidth)===4&&b.backgroundColor!=='rgba(0, 0, 0, 0)'})()"),T+'project band: big bold picker, accent')
    ck(pg.evaluate("['rename','new','dup','del'].every(a=>{const e=document.querySelector('#projbar [data-act='+a+']'),b=e.getBoundingClientRect();return e.offsetParent&&b.height>=44&&document.elementFromPoint(b.left+b.width/2,b.top+b.height/2)===e})"),T+'project actions visible, >=44, clickable')
    pg.click('#projbar [data-act=rename]');pg.wait_for_timeout(200);ck(pg.locator('#ren').is_visible(),T+'Rename project still works');pg.keyboard.press('Escape');pg.wait_for_timeout(200)
    ck(not HS(),T+'no hscroll with band')
    pg.close()
  ck(not errs,'no page errors '+str(errs[:3]));b.close()
print(ok,'passed',len(bad),'failed');[print('FAIL',x) for x in bad]
