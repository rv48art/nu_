// SPDX-License-Identifier: GPL-3.0-or-later
async function testPage(){
 let n=0;
 function check(c,q){if(!c)throw Error(q);n++;parent.document.body.setAttribute('stage',String(n)+' '+q)}
 const click=x=>byId(x).click();
 const width=document.documentElement.clientWidth;
 const fits=()=>check(document.documentElement.scrollWidth===width,'overflow '+width);
 const input=(k,v)=>{byId(k).value=v;byId(k).dispatchEvent(new Event(k.endsWith('Filter')?'change':'input'))};
 fits();
 check(visible.length===72,'photo count');
 for(const img of document.images)img.loading='eager';
 await Promise.all(allShots.map(a=>{let img=a.querySelector('img');return img.complete?Promise.resolve():new Promise((yes,no)=>{img.onload=yes;img.onerror=no})}));
 for(const a of allShots){
   const img=a.querySelector('img');check(img.naturalWidth===+img.getAttribute('width'),'dimensions');
 }
 allShots[0].click();check(viewer.open,'preview');click('backShot');check(here===71,'prev');click('nextShot');check(here===0,'next');
 viewer.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowRight'}));check(here===1,'keyboard');
 check(byId('large').src===byId('openPng').href,'link');check(viewer.offsetWidth<=innerWidth,'dialog width');
 click('close');check(!viewer.open,'close');
 input('screenFilter','5');check(visible.length===15,'install group');
 input('screenQuery','encryption');check(visible.length===1,'search');
 input('screenQuery','zzzzz');check(visible.length===0&&!byId('noShots').hidden,'empty');
 click('clearScreens');check(visible.length===72,'reset');fits();
 section('#tools');check(byId('screenPanel').hidden,'panel');fits();
 check(mapped.length===2606,'total');check(rows.childElementCount===30,'page size');
 for(const d of document.querySelectorAll('details'))d.open=true;
 fits();
 click('next');check(number===1,'next page');click('previous');check(number===0,'previous');
 input('packageFilter','open');check(mapped.length===2572,'Open');
 input('packageQuery','nu-os-workspace');check(mapped.length===1,'nu_');
 input('packageQuery','');input('packageFilter','extra');check(mapped.length===34,'firmware');
 click('next');check(rows.childElementCount===4&&byId('next').disabled,'last page');
 input('packageQuery','iwlwifi');check(mapped.length===1,'extra search');
 input('packageQuery','test void result');check(mapped.length===0&&!byId('noPackages').hidden,'empty packages');
 click('clearPackages');check(mapped.length===2606,'reset packages');
 for(const b of document.querySelectorAll('.suggestions button')){b.click();check(mapped.length>0,'example '+b.textContent);fits()}
 click('clearPackages');let seen=0;
 for(let i=0;i<87;i++){number=i;list();seen+=rows.childElementCount;fits()}
 check(seen===2606,'page items');section('#screens');fits();
 parent.document.body.textContent='PASS '+n+' checks, 72 PNGs and '+seen+' listed packages at '+width+'px';
}
const tick=setInterval(()=>{},2);
testPage().catch(e=>{parent.document.body.textContent='FAIL '+e.message});
