// SPDX-License-Identifier: GPL-3.0-or-later
async function testStatus(){
 let count=0;
 function check(x,n){if(!x)throw Error(n);count++}
 const screen=document.documentElement;
 const target=screen.clientWidth;
 const width=label=>check(screen.scrollWidth===screen.clientWidth,label+' width '+screen.scrollWidth+'/'+screen.clientWidth);
 function choose(id,value){
    const select=byId(id);select.value=value;
    select.dispatchEvent(new Event('change'));
 }
 for(const i of document.images){if(!i.complete)await new Promise(r=>{i.onload=r;i.onerror=r});check(i.naturalWidth>780,'preview')}
 for(const link of links){
    link.click();
    check(link.getAttribute('aria-current')==='page','tab '+link.hash+' '+location.hash);
    check(document.querySelectorAll('section:not([hidden])').length===1,'panel');
    width('panel '+link.hash);
    check(screen.querySelectorAll('nav a[aria-current=page]').length===1,'focus');
    if(link.hash==='#desktop'){
        document.querySelector('#desktop details').open=true;
        for(const v of ['Hardware','Open']){
            choose('edition',v);const image=data.images[v];
            check(byId('digest').textContent===image.hash,'digest');
            check(byId('fw').textContent===String(image.firmware),'firmware');
            check(byId('filename').textContent===image.name,'filename');
            width(v);
        }
    }
    if(link.hash==='#android')check(byId('road').children.length===data.android.length,'milestones')
    if(link.hash==='#security'){
        for(const a of ['','Open','Hardware'])for(const b of ['','usb','disk','optical'])for(const c of ['','strict','secure']){
            choose('machine',a);choose('medium',b);choose('profile',c);
            const wanted=data.sessions.filter(s=>(a===''||a===s.edition)&&(b===''||s.medium===b)&&
             (c===''||c==='secure'&&s.firmware==='secure'||c==='strict'&&s.strict));
            const shown=Array.from(byId('runs').children);
            check(shown.length===wanted.length,'session count');
            if(!wanted.length)check(byId('count').textContent.includes('No sessions'),'empty');
            for(let i=0;i<shown.length;i++){
                const base=shown[i];base.open=true;
                check(base.querySelector('a').getAttribute('href')==='guests/'+wanted[i].id+'.txt','mapping');
                check(base.textContent.includes(wanted[i].edition),'edition');
                if(wanted[i].id==='open-connected')check(base.textContent.includes('60/61')&&base.textContent.includes('61/61')&&base.textContent.includes('confirmation'),'strict history');
                if(wanted[i].strict)check(base.textContent.includes(wanted[i].strict.total+' strict'),'strict total');
            }
            width('sessions '+[a,b,c]);
        }
        byId('reset').click();
        check(byId('runs').children.length===data.sessions.length,'reset');
    }
 }
 parent.document.body.textContent='PASS '+count+' checks at '+target+'px';
}
const tick=setInterval(()=>{},2);
window.addEventListener('error',e=>{parent.document.body.textContent='FAIL '+e.message});
testStatus().catch(e=>{parent.document.body.textContent='FAIL '+e.message});
