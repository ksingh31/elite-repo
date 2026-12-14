import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)));from paths import *
from playwright.sync_api import sync_playwright

SEED="""(()=>{const store=JSON.parse(document.getElementById('store').textContent);const b=store.budgets.find(x=>x.id==='b-demo');const v=b.versions[b.versions.length-1];const it=n=>v.items.find(i=>i.name===n);
let k=0;const U=(name,amt,yes,status,by,note)=>({id:'u'+(++k),name,amt,yes,by,status,note:note||''});
it('Windows and doors').ups=[U('Black exterior frames',1200,true,'Approved','Buyer','Change order signed Apr 14'),U('Triple-pane glazing',6500,false,'Declined','Buyer','Buyer chose double-pane'),U('Oversized patio slider (12 ft)',3800,false,'Quoted','Buyer','Evergreen Lighting Group quote, valid to Dec 15')];
it('Stone').ups=[U('Full stone front elevation',4500,true,'Approved','Buyer','')];
it('Kitchen cabinets').ups=[U('Uppers to ceiling with crown',4200,true,'Approved','Buyer',''),U('Walnut island',2900,false,'Quoted','Buyer','Waiting on buyer')];
localStorage.setItem('ec-calc5',JSON.stringify({base:store.savedAt,data:store,at:new Date().toISOString()}));})()"""

# "We owe vendors" recomputed straight from the store, independently of the app's payModel (bug V3 definition):
# per vendor (canonical name; blank = "(No vendor)") = Σ (invoice − payments tied to it) − its payments not tied to an invoice.
# A loose payment belongs to p.vendor, else to a vendor name (3+ letters) or an old name in vendorAlias found in its ref + note
# (longest first; same-case text on the same line first). We owe = Σ of the vendors still owed (> $0.005). Needs window.__co.
WE_OWE_JS = r"""(()=>{const s=window.__co.store(),C=window.__co.vCanon,cl=n=>String(n==null?'':n).replace(/\s+/g,' ').trim(),V={},L=[];
  const add=(k,a)=>{V[k]=(V[k]||0)+a;};
  s.budgets.forEach(b=>{const v=b.versions[b.versions.length-1];if(!v)return;v.items.forEach(i=>{const invs=i.invs||[],pays=i.pays||[];
    invs.forEach(x=>add(C(x.vendor)||'(No vendor)',(+x.amt||0)-pays.filter(p=>p.inv===x.id).reduce((t,p)=>t+(+p.amt||0),0)));
    pays.forEach(p=>{if(!p.inv||!invs.some(x=>x.id===p.inv))L.push({i,p});});});});
  const names=Object.keys(V).filter(n=>n.length>=3),A=s.vendorAlias||{};
  const cands=names.map(n=>[n,n]).concat(Object.keys(A).map(o=>[cl(o),C(o)]).filter(([o,t])=>o.length>=3&&t!==o&&names.includes(t))).sort((a,b)=>b[0].length-a[0].length);
  L.forEach(({i,p})=>{let k=p.vendor?C(p.vendor):'';if(!k){const raw=(p.ref||'')+' '+(p.note||''),t=raw.toLowerCase(),h=cands.filter(c=>t.includes(c[0].toLowerCase()));
      if(h.length){const ln=new Set((i.invs||[]).map(x=>C(x.vendor)));k=(h.find(c=>raw.includes(c[0])&&ln.has(c[1]))||h.find(c=>ln.has(c[1]))||h.find(c=>raw.includes(c[0]))||h[0])[1];}}
    if(k)add(k,-(+p.amt||0));});
  return Math.round(Object.values(V).filter(x=>x>0.005).reduce((t,x)=>t+x,0)*100)/100;})()"""
