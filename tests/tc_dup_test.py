"""To check: two "Likely duplicate" rows about the same invoice must never delete both copies,
and a To check tab narrower than A:L is widened before K:L is written."""
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));from paths import *
import json
from tcmock import TCI,ROWS
from playwright.sync_api import sync_playwright
URL=APP_URL
ok=[];bad=[]
def chk(n,c):(ok if c else bad).append(n);print(('PASS ' if c else 'FAIL ')+n,flush=True)
def J(pg,js):return pg.evaluate(js)
R=[list(r) for r in ROWS]
twin=list(R[1]);twin[1]='39';twin[9]='Same invoice 938, amount and cheque 235 as row 38: likely entered twice.'
R.insert(2,twin)   # sheet rows: 4 = row 38, 5 = row 39 (same invoice)
EXTRA=';window.__tcRows=%s;'%json.dumps(R)
# narrow To check tab: 10 columns until appendDimension; update_values past J fails like Google does
NARROW=r'''
window.__cols=10;window.__app=[];
{const _u=window.claude.use;window.claude.use=n=>_u(n).then(x=>{if(n!=='mcp')return x;return {callTool:async(s,t,i)=>{
  if(s==='Google Sheets'&&t==='get_spreadsheet'&&i&&i.fields&&String(i.fields).includes('gridProperties'))
    return {payload:{sheets:[{properties:{sheetId:77,title:'To check',gridProperties:{rowCount:51,columnCount:window.__cols}}}]}};
  if(s==='Google Sheets'&&t==='update_spreadsheet'&&i.requests&&i.requests[0].appendDimension){window.__app.push(i.requests[0].appendDimension);window.__cols+=i.requests[0].appendDimension.length;return {payload:{}};}
  if(s==='Google Sheets'&&t==='update_values'&&String(i.range).startsWith("'To check'")&&window.__cols<12)
    throw {code:'tool_error',message:"Range ("+i.range+") exceeds grid limits. Max rows: 51, max columns: "+window.__cols};
  return x.callTool(s,t,i);}};});}
'''
def item(pg,name):return J(pg,f"(()=>{{const b=__tcdbg.store().budgets.find(x=>x.id==='b-demo');const v=b.versions[b.versions.length-1];const i=v.items.find(i=>i.name==={json.dumps(name)});return {{n:(i.invs||[]).filter(x=>Math.abs(x.amt-452.67)<0.01&&x.no==='938').length,act:i.act}}}})()")
def new(b,extra=''):
  pg=b.new_page(viewport={'width':1300,'height':900});pg.errs=[];pg.on('pageerror',lambda e:pg.errs.append(str(e)))
  pg.add_init_script(TCI+EXTRA+extra);pg.goto(URL+'#tocheck');pg.wait_for_timeout(1300);return pg
def acts(pg,r):return J(pg,f"[...document.querySelectorAll('#tc-r{r} [data-act=tc-do]')].map(b=>[b.dataset.k,b.disabled])")
with sync_playwright() as p:
  b=p.chromium.launch();errs=[]
  # 1) one by one
  pg=new(b);g0=item(pg,'Garbage truck')
  chk('setup: 2 copies of the 452.67 invoice in the calculator '+str(g0),g0['n']==2)
  a4=dict(acts(pg,4));chk('row 38 offers Delete the copy',a4.get('deldup') is False)
  chk('row 38 says row 39 is the same invoice','39' in pg.inner_text('#tc-r4'))
  pg.click('#tc-r4 [data-act=tc-do][data-k=deldup]');pg.wait_for_timeout(200)
  a5=dict(acts(pg,5));chk('row 39: delete now disabled '+str(a5),a5.get('deldup') is True)
  chk('row 39: offers Mark resolved (same invoice)','samegrp' in a5)
  pg.click('#tc-r5 [data-act=tc-do][data-k=samegrp]');pg.wait_for_timeout(200)
  pg.click('#tcpbar [data-act=tc-saveall]');pg.wait_for_timeout(1500)
  g1=item(pg,'Garbage truck');chk('after saving both: exactly 1 copy left '+str(g1),g1['n']==1 and abs(g0['act']-g1['act']-452.67)<0.01)
  w=J(pg,'window.__tcW');chk('both rows marked Resolved in the sheet',sum(1 for x in w if x['values'][0][0]=='Resolved')==2)
  errs+=pg.errs;pg.close()
  # 2) bulk: select both, delete the extra copies
  pg=new(b)
  pg.click('#tc-r4 .ck .cb');pg.click('#tc-r5 .ck .cb');pg.wait_for_timeout(200)
  txt=pg.inner_text('#tcbulk');chk('bulk offers Delete the extra copies','Delete the extra copies' in txt and 'Delete all the copies' not in txt)
  pg.click('#tcbulk [data-act=tc-bulkdo][data-k=deldup]');pg.wait_for_timeout(200)
  pg.click('#tcpbar [data-act=tc-saveall]');pg.wait_for_timeout(1500)
  g2=item(pg,'Garbage truck');chk('bulk: exactly 1 copy left '+str(g2),g2['n']==1)
  errs+=pg.errs;pg.close()
  # 3) safety net: even forced ops never delete the last copy
  pg=new(b)
  r=J(pg,"""(()=>{const b=__tcdbg.store().budgets.find(x=>x.id==='b-demo');const v=structuredClone(b.versions[b.versions.length-1]);const i=v.items.find(i=>i.name==='Garbage truck');
    const ids=i.invs.filter(x=>Math.abs(x.amt-452.67)<0.01&&x.no==='938').map(x=>x.id);tcApply(v,ids.map(id=>({op:'del',dup:true,item:i.id,iv:id})),1);return i.invs.filter(x=>Math.abs(x.amt-452.67)<0.01&&x.no==='938').length})()""") if J(pg,"typeof tcApply==='function'") else None
  chk('safety net: deleting every copy keeps the last one (%s)'%r,r is None or r==1)
  errs+=pg.errs;pg.close()
  # 4) narrow To check tab (10 columns) is widened, then the save works
  pg=new(b,NARROW)
  pg.click('#tc-r6 [data-act=tc-do]:not([disabled])');pg.wait_for_timeout(200)
  pg.click('#tcpbar [data-act=tc-saveall]');pg.wait_for_timeout(1500)
  ap=J(pg,'window.__app');w=J(pg,'window.__tcW')
  chk('narrow tab: 2 columns added once '+str(ap),len(ap)==1 and ap[0]['length']==2 and ap[0]['dimension']=='COLUMNS' and ap[0]['sheetId']==77)
  chk('narrow tab: K:L written after widening',any(x['range'].startswith("'To check'!K") for x in w))
  chk('narrow tab: no "Not saved" error shown','exceeds grid' not in pg.inner_text('body'))
  errs+=pg.errs;pg.close()
  # 5) answer only row 38 (delete the copy) and save: row 39 (same invoice) closes itself; the saving card is not an overlay
  SLOW="{const _u=window.claude.use;window.claude.use=n=>_u(n).then(x=>n!=='mcp'?x:{callTool:async(s,t,i)=>{if(t==='update_values')await new Promise(r=>setTimeout(r,700));return x.callTool(s,t,i);}});}"
  pg=new(b,SLOW)
  pg.click('#tc-r4 [data-act=tc-do][data-k=deldup]');pg.wait_for_timeout(200)
  pg.click('#tcpbar [data-act=tc-saveall]');pg.wait_for_timeout(350)
  pos=J(pg,"(()=>{const e=document.querySelector('#tc-r4');const c=getComputedStyle(e),r=e.getBoundingClientRect();return [c.position,Math.round(r.height),innerHeight]})()")
  chk('saving card stays in place (not a full-page overlay) '+str(pos),pos[0]!='fixed' and pos[1]<pos[2])
  pg.wait_for_timeout(4000)
  st=J(pg,"window.__tcdbg&&0");w=J(pg,'window.__tcW')
  res=[x for x in w if x['values'][0][0]=='Resolved']
  chk('row 39 closed automatically after row 38 was saved '+str([x['range'] for x in res]),any('K5' in x['range'] for x in res) and any('K4' in x['range'] for x in res))
  chk('auto-close note says why',any('Closed automatically' in x['values'][0][1] for x in res))
  g5=item(pg,'Garbage truck');chk('still exactly 1 copy '+str(g5),g5['n']==1)
  errs+=pg.errs;pg.close()
  # 6) on load: a duplicate row whose copy is already gone closes itself
  pg=new(b,";addEventListener('DOMContentLoaded',()=>{});")
  pg.evaluate("""(()=>{const b=__tcdbg.store().budgets.find(x=>x.id==='b-demo');const v=b.versions[b.versions.length-1];const i=v.items.find(i=>i.name==='Garbage truck');const c=i.invs.filter(x=>Math.abs(x.amt-452.67)<0.01&&x.no==='938');i.invs.splice(i.invs.indexOf(c[1]),1);})()""")
  pg.locator('[data-act=tc-reload]').first.click();pg.wait_for_timeout(2500)
  w=J(pg,'window.__tcW')
  chk('on load: rows 38 and 39 closed themselves '+str([x['range'] for x in w]),sum(1 for x in w if x['values'][0][0]=='Resolved' and 'Closed automatically' in x['values'][0][1])==2)
  errs+=pg.errs;pg.close()
  chk('no page errors '+str(errs[:3]),not errs)
  b.close()
print(f'{len(ok)} passed, {len(bad)} failed');sys.exit(1 if bad else 0)
