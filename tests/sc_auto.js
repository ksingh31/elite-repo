// Test helper (suites written before "Send this email?"): plays the user who presses "Send email" in that popup.
// The popup itself is tested in gmenq_test.py. Counts the questions in window.__scAsked.
(()=>{window.__scAsked=0;const go=()=>{const q=document.getElementById('qmodal'),t=document.getElementById('qmt');
  if(!window.__scOff&&q&&!q.hidden&&t&&t.textContent==='Send this email?'&&!q.__sc){q.__sc=1;window.__scAsked++;setTimeout(()=>{q.__sc=0;const b=document.getElementById('qmok');if(!q.hidden&&b)b.click();},20);}};
  const start=()=>{try{new MutationObserver(go).observe(document.documentElement,{subtree:true,attributes:true,attributeFilter:['hidden'],childList:true,characterData:true});}catch(_){}};
  if(document.documentElement)start();else document.addEventListener('DOMContentLoaded',start);})();
