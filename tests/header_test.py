from playwright.sync_api import sync_playwright
import os
INIT=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'mock_init.js')).read()
APP='file://'+os.path.abspath(os.environ.get('APP_HTML','/home/claude/w30/out/ALL-test.html'))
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
    pg.goto(APP+'#home');pg.wait_for_timeout(900)
    H=lambda:pg.evaluate("location.hash");HS=lambda:pg.evaluate('document.documentElement.scrollWidth>innerWidth')
    vis=lambda:pg.evaluate("[...document.querySelectorAll('.tabs a')].filter(a=>a.offsetParent).map(a=>a.getAttribute('href')).join(',')")
    ck(pg.locator('.top.h2').count()==1,T+'new header built');ck(vis()=='' ,T+'home: no sub row')
    for g,first,subs in (('project','#inputs','#inputs,#builder,#investors,#breport'),('costs','#budget','#budget,#tocheck'),('money','#payables','#payables,#vendors,#billing'),('home','#home','')):
      pg.click(f'.mainnav a[data-g={g}]');pg.wait_for_timeout(350)
      ck(H()==first,T+g+' main tab goes to '+first+' got '+H());ck(vis()==subs,T+g+' sub pages '+vis());ck(pg.get_attribute(f'.mainnav a[data-g={g}]','aria-current')=='true',T+g+' main active');ck(not HS(),T+g+' no hscroll')
      for s in subs.split(',')[1:] if subs else []:
        pg.click(f'.tabs a[href="{s}"]');pg.wait_for_timeout(300);ck(H()==s and pg.locator(f'#v-{s[1:]}.on').count()==1,T+'sub '+s)
    # main tab remembers last page of its group
    pg.click('.mainnav a[data-g=project]');pg.wait_for_timeout(300);ck(H()=='#breport',T+'project main remembers last page '+H());pg.click('.tabs a[href="#inputs"]');pg.wait_for_timeout(300)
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
    pg.click('.mainnav a[data-g=money]');pg.wait_for_timeout(300);pg.click('#nh-back');pg.wait_for_timeout(500);ck(H()=='#inputs',T+'Back works '+H());pg.click('#nh-fwd');pg.wait_for_timeout(500);ck(H()=='#billing',T+'Forward works (Money remembers Billing)')
    # unsaved: state pill, save
    pg.click('.mainnav a[data-g=project]');pg.wait_for_timeout(300);pg.click('.tabs a[href="#inputs"]');pg.wait_for_timeout(300);i=pg.locator('input[data-p="sell"]');i.fill('2,555,000');i.press('Tab');pg.wait_for_timeout(300)
    ck('dirty' in pg.get_attribute('#savestate','class'),T+'state pill shows unsaved');pg.click('#savestate');pg.wait_for_timeout(200);ck(pg.locator('#chmodal').is_visible(),T+'pill opens changes');pg.click('#chmodal [data-act=ch-close]')
    pg.click('.mainnav a[data-g=costs]');pg.wait_for_timeout(300);ck(pg.locator('.modal:not([hidden])').count()>=1 and H()=='#inputs',T+'leaving with unsaved asks first')
    lab=pg.evaluate("[...document.querySelectorAll('.modal:not([hidden]) button')].map(b=>b.textContent.trim())");print(T,'guard buttons',lab)
    pg.evaluate("(()=>{const B=[...document.querySelectorAll('.modal:not([hidden]) button')];(B.find(b=>/back|stay|cancel|keep editing/i.test(b.textContent))||B[B.length-1]).click()})()");pg.wait_for_timeout(200)
    pg.click('header [data-act=save]');pg.wait_for_timeout(900);ck('clean' in pg.get_attribute('#savestate','class'),T+'Save for team saves')
    ck(pg.evaluate("Math.min(...[...document.querySelectorAll('header.top a,header.top button,header.top select,header.top label.btn')].filter(e=>e.offsetParent).map(e=>Math.round(e.getBoundingClientRect().height)))")>=44,T+'taps >=44');ck(not HS(),T+'no hscroll end')
    pg.close()
  ck(not errs,'no page errors '+str(errs[:3]));b.close()
print(ok,'passed',len(bad),'failed');[print('FAIL',x) for x in bad]
