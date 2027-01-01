// SPDX-License-Identifier: GPL-3.0-or-later
async function testPage(){
const out=[];
function check(x,n){if(!x)throw Error(n);out.push(n);parent.document.body.setAttribute('stage',out.length+' '+n)}
const V=document.querySelector('video');
const width=document.documentElement.clientWidth;
check(document.documentElement.scrollWidth===width,'initial width '+width);
for(const a of document.querySelectorAll('a[href^="#"]'))check(document.querySelector(a.getAttribute('href')),'anchor');
for(const image of document.images)image.loading='eager';
await Promise.all([...document.images].map(x=>x.decode()));
for(const image of document.images){
 image.loading="eager";

 check(image.naturalWidth>780 && image.clientWidth<=width,'image '+image.src)
}
for(const det of document.querySelectorAll('details')){
 det.open=true;
 check(det.open&&document.documentElement.scrollWidth===width,'details');
}
let count=0;
for(const a of document.querySelectorAll('#playlist a')){
 const ready=new Promise((yes,no)=>{
  V.onloadedmetadata=()=>yes(V.duration);
  V.onerror=()=>no(Error('video '+a.href+' '+V.error?.message));
 });
 a.click();
 const length=await ready;V.pause();
 const t=a.querySelector('.time').textContent.split(':').map(Number);
 check(length>1&&Math.abs(length-(t[0]*60+t[1]))<1,'video length');
 check(V.videoWidth===1440&&V.videoHeight===960,'video size');
 check(V.src===a.href&&document.getElementById('direct').href===a.href,'source');
 check(document.getElementById('subtitle').textContent===a.dataset.description,'caption');
 check(document.querySelectorAll('#playlist a[aria-current=true]').length===1 && a.getAttribute('aria-current')==='true','selection');
 check(document.documentElement.scrollWidth===width,'fit at '+width);
 count++;
}
check(count===18,'18 clips');parent.document.body.textContent='PASS '+out.length+' checks '+count+' MP4s '+width+'px';
}
const tick=setInterval(()=>{},2);
testPage().catch(e=>{parent.document.body.textContent='FAIL '+e.message});
