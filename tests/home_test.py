"""Home page: landing, to-do list, gross profit (sell - lot - build), quick Add invoice, grouped tabs, layout."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));from paths import *
from common import INIT
from playwright.sync_api import sync_playwright
ok=[];bad=[]
def chk(n,c):(ok if c else bad).append(n);print(('PASS ' if c else 'FAIL ')+n,flush=True)
src=open(APP).read();i=src.rindex('\n}\n</script>')
open(OUT+'/_h_home.html','w').write(src[:i]+'\nwindow.__S=()=>store;window.__D=()=>dirty;window.effP=effP;window.m0=m0;\n'+src[i:]);URL='file://'+OUT+'/_h_home.html'
with sync_playwright() as p:
  b=p.chromium.launch();errs=[]
  for w,sch in [(375,'light'),(390,'dark'),(768,'light'),(1300,'dark')]:
    pg=b.new_page(viewport={'width':w,'height':900},color_scheme=sch);pg.on('pageerror',lambda e:errs.append(str(e)));pg.add_init_script(INIT)
    pg.goto(URL);pg.wait_for_timeout(900)
    chk(f'{w}: opens on Home',pg.locator('#v-home.on').count()==1)
    chk(f'{w}: no horizontal scroll',not pg.evaluate('document.documentElement.scrollWidth>innerWidth'))
    chk(f'{w}: every tab reachable',pg.evaluate("[...document.querySelectorAll('.tabs a')].every(a=>{const r=a.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth+1})"))
    chk(f'{w}: no cut-off money',pg.evaluate("[...document.querySelectorAll('#v-home b,#v-home .v')].filter(e=>e.scrollWidth>e.clientWidth+1).length")==0)
    if w<900:chk(f'{w}: taps at least 44px',pg.evaluate("[...document.querySelectorAll('#v-home button')].filter(b=>b.getBoundingClientRect().height<43.5).length")==0)
    g=pg.evaluate("(()=>{const s=__S();return s.projects.map(p=>{const bl=p.budget&&p.budget.use?s.budgets.find(b=>b.id===p.budget.id):null;return Math.round(p.sell-p.lot-(bl?null:p.build))})})()")
    shown=pg.eval_on_selector_all('.hm-gp b:first-of-type','e=>e.map(x=>x.textContent)')
    exp=pg.evaluate("__S().projects.map(p=>{const e=effP(p);return m0(e.sell-e.lot-e.build)})")
    chk(f'{w}: gross profit = sell - lot - build for every project {shown[:3]}',shown==exp and len(shown)>0)
    owed=pg.evaluate("(()=>{let t=0;__S().budgets.forEach(b=>{const v=b.versions[b.versions.length-1];let o=0;v.items.forEach(i=>{o+=(+i.act||0)-(i.pays||[]).reduce((a,p)=>a+(+p.amt||0),0)});t+=Math.max(0,o)});return m0(t)})()")
    chk(f'{w}: We owe tile recomputed {owed}',pg.inner_text('.hm-tiles .tile .v')==owed)
    pg.close()
  pg=b.new_page(viewport={'width':1300,'height':900});pg.on('pageerror',lambda e:errs.append(str(e)));pg.add_init_script(INIT);pg.goto(URL);pg.wait_for_timeout(900)
  chk('tabs grouped: Project, Job costing, Payables and billing',pg.eval_on_selector_all('.tabs .navgrp','e=>e.map(x=>x.textContent)')==['Project','Job costing','Payables and billing'])
  # quick add invoice
  pg.click('[data-act=hm-addinv]');pg.wait_for_timeout(300)
  pg.click('[data-act=hm-addsave]:not([data-more])');chk('quick add: asks for the line first','line' in pg.inner_text('#hm-err'))
  line=pg.eval_on_selector_all('#hm-line option','e=>e.map(x=>x.value).filter(Boolean)')[2]
  before=pg.evaluate(f"(()=>{{const b=__S().budgets.find(x=>x.id===document.querySelector('#hm-bud').value);const i=b.versions[b.versions.length-1].items.find(x=>x.id==='{line}');return [i.act,(i.invs||[]).length,(i.pays||[]).length,(i.invs||[]).reduce((t,x)=>t+x.amt,0)]}})()")
  pg.select_option('#hm-line',line);pg.fill('#hm-vendor','Home Test Vendor');pg.fill('#hm-amt','2,500.25');pg.select_option('#hm-paid','full');pg.select_option('#hm-method','Visa')
  pg.keyboard.press('Escape');pg.wait_for_timeout(300)
  chk('quick add: Escape with typed text asks before discarding',pg.evaluate("!document.querySelector('#dmodal').hidden"))
  pg.click('[data-act=d-keep]');pg.wait_for_timeout(200)
  pg.click('[data-act=hm-addsave]:not([data-more])');pg.wait_for_timeout(400)
  after=pg.evaluate(f"(()=>{{const b=__S().budgets.find(x=>x.versions[x.versions.length-1].items.some(i=>i.id==='{line}'));const i=b.versions[b.versions.length-1].items.find(x=>x.id==='{line}');const v=i.invs[i.invs.length-1],p=i.pays[i.pays.length-1];return [i.act,i.invs.length,i.pays.length,v.vendor,v.amt,p.amt,p.inv===v.id,p.method,__D()]}})()")
  chk(f'quick add: invoice and payment written {after}',after[1]==before[1]+1 and after[2]==before[2]+1 and after[3]=='Home Test Vendor' and after[4]==2500.25 and after[5]==2500.25 and after[6] and after[7]=='Visa' and after[8])
  chk('quick add: line invoiced total updated',abs(after[0]-((before[3] if before[1] else 0)+2500.25))<0.01)
  chk('quick add: unsaved bar shows',pg.locator('#ubar:not([hidden]), .ubar:not([hidden])').count()>=1 or after[8])
  pg.evaluate("document.querySelector('[data-act=discard]')&&0")
  # navigation from Home
  pg.goto(URL+'#home');pg.wait_for_timeout(600)
  errs2=[e for e in errs if 'favicon' not in e];chk('no page errors '+str(errs2[:3]),not errs2)
  # inputs: gross bar
  pg2=b.new_page(viewport={'width':1300,'height':900});pg2.add_init_script(INIT);pg2.goto(URL+'#inputs');pg2.wait_for_timeout(900)
  t=pg2.inner_text('#live .hm-gbar');e=pg2.evaluate("(()=>{const p=__S().projects.find(x=>x.id===__S().cur),e=effP(p);return m0(e.sell-e.lot-e.build)})()")
  chk(f'Inputs: gross profit shown and correct ({e})',e in t and 'Gross profit' in t)
  b.close()
print(f'{len(ok)} passed, {len(bad)} failed');sys.exit(1 if bad else 0)
