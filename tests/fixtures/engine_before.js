// Frozen copy of the profit engine (calc) BEFORE the bug-log batch "engine" (P2-P10), taken from base.html.
// tests/fix_engine_test.py runs it next to the app's engine to prove normal projects still give the exact same numbers.
function calc(p,co){
  const isNum=v=>v!==null&&v!==''&&v!==undefined&&!isNaN(v);
  const sum=a=>a.reduce((s,x)=>s+x,0);
  const lb=p.lot+p.build, g=co.gstRate;
  // realtor: commission per side = tier x first rate + rest x rest rate
  const netSell=p.sell/(1+g), gstIn=p.sell-netSell;
  const buildGst=p.buildGst!==false, buildNet=buildGst?p.build/(1+g):p.build, gstCredit=buildGst?p.build-buildNet:p.build*g, gstNet=gstIn-gstCredit;
  const side=co.tier*co.firstRate+Math.max(0,netSell-co.tier)*co.restRate;
  const realtorBoth=2*side*(1+g), realtorHD=(co.hdFlat+side)*(1+g);
  const realtor=p.sale==='hd'?realtorHD:realtorBoth;
  const taxAuto=p.lot*co.taxRate+(p.taxWait?netSell*co.taxRate*p.close/12:0), tax=isNum(p.taxOv)?+p.taxOv:taxAuto;
  const ohCalc=co.projects?(co.salary*(1+co.raise)+co.office+co.misc)/co.projects:0;
  const ohCo=co.ohMode==='flat'?(+co.ohFlat||0):ohCalc, overhead=isNum(p.ohOv)?+p.ohOv:ohCo;
  const costs=[{l:'Lot price',v:p.lot,up:1,lb:1},{l:buildGst?'Build cost (before GST)':'Build cost',v:buildNet,up:1,lb:1},
    {l:'Lawyer fee',v:p.lawyer,up:co.lawyerUp},{l:'Overhead',v:overhead,up:1},
    {l:p.sale==='hd'?'Realtor (Honest Door, incl. GST)':'Realtor, both sides (incl. GST)',v:realtor,up:0},{l:'Property tax',v:tax,up:1},
    ...p.extras.map(e=>({l:e.label||'Other cost',v:+e.amount||0,up:+e.up||0}))];
  const base=sum(costs.map(c=>c.v)), profit0=netSell-base, rate0=base?profit0/base:0;
  const upOther=sum(costs.filter(c=>!c.lb).map(c=>c.v*c.up));
  // draw schedule: draws evenly spaced from first draw to build complete; all paid off at sale
  const before=Math.max(0,+p.sched.before||0), T=before+p.close, buildM=before, N=p.sched.draws.length;
  const bm=+p.buildMonths||0, done=bm>0?Math.min(1,Math.max(0,(bm-before)/bm)):0, loanAt=Math.max(0,bm-before);
  const draws=p.sched.draws.map((d,k)=>{const at=N>1?k*buildM/(N-1):0;return {share:+d||0,at,out:Math.max(0,T-at)};});
  const drawTotal=sum(draws.map(d=>d.share)), yrs=sum(draws.map(d=>d.share*d.out/12));
  const otherCost=ls=>sum((ls||[]).map(x=>(+x.amount||0)*((+x.rate||0)*(+x.months||0)/12+(+x.fee||0))));
  const prePeak=p.lot+buildNet*done+upOther;
  const D=(+p.preBuild||0)+bm+(+p.close||0), ann=r=>r==null||D<=0||r<=-1?null:Math.pow(1+r,12/D)-1;
  const mk=(key,name,loan,fee,lotInt,drawInt,loans,perMonth,draw,lotAmt)=>{const interest=lotInt+drawInt,other=otherCost(loans),fin=fee+interest+other,spent=base+fin,profit=netSell-spent,cash=base-loan+fin;
    const peak=draw?Math.max(cash,prePeak-lotAmt+lotInt):cash;
    return {key,name,loan,lotAmt,fee,lotInt,drawInt,interest,other,fin,spent,profit,cash,peak,roi:cash>0?profit/cash:0,roiPeak:peak>0?profit/peak:0,annRoi:ann(cash>0?profit/cash:0),annPeak:ann(peak>0?profit/peak:0),perMonth};};
  const L=p.lotLoan, lotLoan=L.ltv*p.lot;
  const apLoan=p.ap.ltv*lb, pvLoan=p.priv.ltv*lb, apLotMonths=Math.max(0,+p.ap.lotMonths||0);
  // Private: down payment at purchase, draw 1 at purchase = rest of the lot + extra, rest split equally at completion points
  const pre=+p.preBuild||0, pEnd=pre+bm+(+p.close||0), pDown=lb-pvLoan;
  const pFirst=Math.min(pvLoan,Math.max(0,p.lot-pDown)+(+p.priv.first||0));
  const pMs=(p.priv.ms&&p.priv.ms.length?p.priv.ms:[0.3,0.6,1]).map(x=>Math.min(1,Math.max(0,+x||0)));
  const pEach=pMs.length?Math.max(0,pvLoan-pFirst)/pMs.length:0;
  const pdraws=[{label:'At lot purchase',amt:pFirst,at:0},...pMs.map(f=>({label:'At '+Math.round(f*100)+'% built',amt:pEach,at:pre+f*bm}))].map(d=>({...d,out:Math.max(0,pEnd-d.at),int:d.amt*p.priv.rate*Math.max(0,pEnd-d.at)/12}));
  const pvInt=pdraws.reduce((t,d)=>t+d.int,0);
  // Cash + Private: lot (and early build) in cash; a private draw loan approved as a % of lot + build (or build only),
  // drawn at months after build start, as % of the approval or fixed amounts. Fee is on the approved amount, interest only on what is drawn, until the sale closes.
  const C=p.cp||{},cpBase=C.base==='build'?(+p.build||0):lb,cpA=Math.max(0,(+C.ltv||0)*cpBase),cpRate=+C.rate||0;
  let cpLeft=cpA;const cpdraws=(C.draws||[]).map((d,i)=>{const want=Math.max(0,C.mode==='amt'?(+d.v||0):(+d.v||0)*cpA),amt=Math.min(want,cpLeft);cpLeft-=amt;
    const after=Math.max(0,+d.at||0),at=pre+after,out=Math.max(0,pEnd-at);return {label:'Draw '+(i+1),after,want,amt,at,out,int:amt*cpRate*out/12,late:at>=pEnd&&amt>0};});
  const cpDrawn=sum(cpdraws.map(d=>d.amt)),cpInt=sum(cpdraws.map(d=>d.int)),cpWant=sum(cpdraws.map(d=>d.want)),cpFee=cpA*(+C.fee||0);
  const cp={approved:cpA,base:cpBase,drawn:cpDrawn,undrawn:Math.max(0,cpA-cpDrawn),over:Math.max(0,cpWant-cpA),fee:cpFee,int:cpInt};
  {let before=0;const spendAt=t=>p.lot+upOther+buildNet*(bm>0?Math.min(1,Math.max(0,(t-pre)/bm)):1);cp.peakPts=cpdraws.map(d=>{const v=spendAt(d.at)+(before>0?cpFee:0)-before;before+=d.amt;return v;});}
  const opts=[mk('lot','A Lender',lotLoan,0,lotLoan*L.rate*L.months/12,0,L.loans,lotLoan*L.rate/12,0,lotLoan),
    mk('ap','A Lender + Private',apLoan,apLoan*p.ap.fee,lotLoan*L.rate*apLotMonths/12,apLoan*p.ap.rate*yrs,p.ap.loans,apLoan*p.ap.rate/12,1,lotLoan),
    mk('priv','Private',pvLoan,pvLoan*p.priv.fee,0,pvInt,p.priv.loans,pvLoan*p.priv.rate/12,0,0),
    mk('cp','Cash + Private',cpDrawn,cpFee,0,cpInt,C.loans,cpDrawn*cpRate/12,0,0),
    mk('cash','All cash',0,0,0,0,[],0,0,0)];
  {const o=opts.find(x=>x.key==='cp');o.peak=Math.max(o.cash,...cp.peakPts);o.roiPeak=o.peak>0?o.profit/o.peak:0;o.annPeak=ann(o.roiPeak);}
  const inv=p.investors.map(i=>({name:i.name||'Investor',cash:+i.amount||0,earn:(+i.amount||0)*rate0}));
  const invCash=sum(inv.map(i=>i.cash)), invEarn=sum(inv.map(i=>i.earn));
  const s=opts.find(o=>o.key===p.use)||opts[0];
  const coCash=s.cash-invCash, coNet=profit0-invEarn-s.fin;
  return {side,realtorBoth,realtorHD,realtor,netSell,gstIn,gstCredit,gstNet,buildNet,buildGst,tax,taxAuto,ohCalc,ohCo,overhead,costs,base,profit0,rate0,upOther,
    T,buildM,bm,done,loanAt,prePeak,draws,drawTotal,pdraws,pDown,pEnd,cpdraws,cp,opts,inv,invCash,invEarn,sel:s,coCash,coNet,coRoi:coCash>0?coNet/coCash:null,coAnn:coCash>0?ann(coNet/coCash):null,D,annInv:ann(rate0)};
}
