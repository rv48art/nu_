/* Portable interactive scenes. These functions are also embedded in the
   exported HTML. Variables from the user's project are always data. */
function nuSkin(){
 return `
.nu-show{container-type:inline-size;display:flex;flex-direction:column;justify-content:center;align-items:center;color:#fff;line-height:1.55;flex:1;min-width:0;width:100%;padding:clamp(8px,2vw,24px);box-sizing:border-box;font:15px/1.5 NuMono,ui-monospace,monospace}
.nu-show *{box-sizing:border-box}
.nu-show button,.nu-show input{font:inherit}
.nu-show button{cursor:pointer;background:#242527;color:#fff;border:1px solid #444649;border-radius:12px;padding:10px 18px;font-weight:600;touch-action:manipulation}
.nu-show button:hover{border-color:var(--ink)}.nu-show button:focus-visible{outline:2px solid white;outline-offset:3px}
.nu-show button.nu-go{background:var(--ink);color:var(--on);border-color:transparent}
.nu-show h1,.nu-show h2,.nu-show p{margin:0;white-space:pre-line;overflow-wrap:anywhere;line-height:1.33}
.nu-show .nu-card{min-width:0;max-width:100%;width:400px;border-radius:26px;padding:clamp(18px,7cqw,38px);background:#121416;color:#fff;box-shadow:0 10px 35px #0003;border:1px solid #fff2}
.nu-show .nu-card h2{font-size:clamp(20px,7cqw,30px);letter-spacing:-.05em}
.nu-show .nu-row{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}
.nu-show .nu-note{font-size:12px;color:#b8bdc6;letter-spacing:.01em}
.nu-show .nu-ring{width:min(230px,76%);aspect-ratio:1;margin:24px auto;display:grid;place-items:center;position:relative}
.nu-show .nu-ring svg{width:100%;height:100%;position:absolute;inset:0;transform:rotate(-90deg)}
.nu-show .nu-score{font-size:clamp(35px,15cqw,60px);text-align:center;line-height:1;font-weight:600;letter-spacing:-.05em}
.nu-show .nu-score small{display:block;color:#a5abb0;font-size:13px;font-weight:400;margin:8px 0 0;letter-spacing:0}
.nu-show .nu-count{display:grid;grid-template-columns:52px 1fr;gap:10px;margin:12px 0}
.nu-show .nu-count button{padding:10px 5px}
.nu-show .nu-reset{background:transparent;padding:5px 0;border:0;text-decoration:underline;text-underline-offset:4px;font-size:12px;font-weight:400;color:#ccc}
.nu-show .nu-game{max-width:720px;width:100%;min-width:0;padding:2px}
.nu-show .nu-board{display:block;width:100%;aspect-ratio:14/9;touch-action:none;border-radius:14px;background:#0d1523;outline:none}
.nu-show .nu-board:focus-visible{outline:2px solid var(--ink);outline-offset:3px}
.nu-show .nu-arrows{display:grid;grid-template-columns:repeat(3,46px);gap:4px;margin:0 auto}
.nu-show .nu-arrows button{padding:0;font:22px/40px system-ui;border-radius:10px}
.nu-show .nu-gamebar{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:12px 0}
.nu-show .nu-msg{max-width:60%;white-space:pre-line;font-size:13px;color:#d9e3eb}
.nu-show .nu-web{background:#f5f2e9;color:#15232c;border-radius:3px;width:100%;max-width:1190px;overflow:hidden;font-family:Arial,sans-serif}
.nu-show .nu-top{padding:5% 7%;display:flex;gap:14px;align-items:center;font-size:clamp(11px,2.4cqw,18px);font-weight:bold;overflow-wrap:anywhere}
.nu-show .nu-dot{width:20px;aspect-ratio:1;flex:none;border-radius:50%;box-shadow:8px 0 #15232c;margin-right:8px;background:var(--ink)}
.nu-show .nu-top span:last-child{margin-left:auto;font-size:11px;text-transform:uppercase;letter-spacing:.15em}
.nu-show .nu-grid{display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,1fr);gap:6%;padding:4% 7% 9%;align-items:center}
.nu-show .nu-grid h1{font-family:Georgia,serif;font-weight:400;line-height:.98;font-size:clamp(34px,7cqw,90px);letter-spacing:-.06em;max-width:100%}
.nu-show .nu-grid p{margin:22px 0 24px;font-size:clamp(15px,2.1cqw,22px);line-height:1.5;color:#48575a}
.nu-show .nu-grid button{border:0;border-radius:99px;background:#15232c;padding:13px 22px;max-width:100%;overflow-wrap:anywhere}
.nu-show .nu-sun{aspect-ratio:4/5;position:relative;overflow:hidden;background:var(--ink);border-radius:49% 49% 5px 5px}
.nu-show .nu-sun i{position:absolute;background:#fff2c0;border-radius:50%;width:43%;aspect-ratio:1;top:24%;left:30%}
.nu-show .nu-sun i:nth-child(2){background:#15232c;top:49%;left:-83%;width:170%}
.nu-show .nu-sun i:nth-child(3){background:#f5f2e9;top:57%;left:21%;width:138%}
.nu-show .nu-sun i:nth-child(4){background:#15232c;top:78%;left:-38%;width:145%}
.nu-show .nu-bottom{padding:5% 7% 7%;border-top:1px solid #15232c33;font-size:clamp(16px,2.3cqw,22px);line-height:1.6}
.nu-show .nu-bottom summary{font-family:Georgia,serif;font-size:1.6em;cursor:pointer}
.nu-show .nu-bottom p{max-width:52ch;margin-top:1em}
.nu-show pre{font:inherit;white-space:pre-wrap;overflow-wrap:anywhere;max-width:100%;margin:16px 0;color:var(--ink)}
@container(max-width:550px){.nu-show .nu-grid{grid-template-columns:1fr;gap:24px;padding-top:8%}.nu-show .nu-sun{aspect-ratio:1;max-width:340px}.nu-show .nu-grid h1{font-size:12cqw}.nu-show .nu-top span:last-child{display:none}.nu-show .nu-arrows{grid-template-columns:repeat(3,40px)}.nu-show .nu-msg{font-size:12px}.nu-show .nu-gamebar{gap:6px;flex-wrap:wrap}.nu-show .nu-gamebar .nu-msg{max-width:100%;width:100%;text-align:center}.nu-show .nu-game .nu-gamebar{margin-bottom:0}}
`;
}
function nuExperience(root,p,vm,edit){
 "use strict";
 const node=(parent,tag,cls="",value="")=>{
   const el=document.createElement(tag);el.className=cls;el.textContent=value;parent.append(el);return el
 };
 const btn=(parent,title,click,cls="")=>{const b=node(parent,"button",cls,title);b.type="button";b.onclick=click;return b};
 const ink=/^#[0-9a-f]{6}$/i.test(p.color)?p.color:"#a3e6ba";
 const luma=[1,3,5].reduce((s,i,k)=>s+parseInt(ink.slice(i,i+2),16)*[.299,.587,.114][k],0);
 root.replaceChildren();
 const shell=node(root,"section","nu-show");shell.style.setProperty("--ink",ink);shell.style.setProperty("--on",luma>142?"#121416":"white");
 function fail(error){const el=node(shell,"pre","",String(error.message||error));el.setAttribute("role","alert")}
 try{
  if(p.mode==="app"){
    const vmcode=vm.parse(p.rule),card=node(shell,"section","nu-card"),header=node(card,"div","nu-row");
    node(header,"span","nu-note",p.caption);
    btn(header,"Reset",()=>change(0),"nu-reset");
    node(card,"h2","",p.title);
    const ring=node(card,"div","nu-ring");ring.setAttribute("aria-live","polite");
    const svgNS="http://www.w3.org/2000/svg";
    const graphic=document.createElementNS(svgNS,"svg");graphic.setAttribute("viewBox","0 0 220 220");
    ring.append(graphic);
    function circle(stroke){
      const c=document.createElementNS(svgNS,"circle");
      for(const [k,v]of Object.entries({cx:110,cy:110,r:98,stroke,"stroke-width":13,fill:"none","stroke-linecap":"round",pathLength:100}))c.setAttribute(k,v);
      graphic.append(c);return c;
    }
    circle("#2d3136");const arc=circle(ink);arc.style.transition="stroke-dasharray .2s ease";
    const big=node(ring,"div","nu-score"),number=node(big,"span"),goal=node(big,"small","of "+p.goal);
    const bar=node(card,"div","nu-count");
    const minus=btn(bar,"−",()=>change(-1));minus.setAttribute("aria-label","Subtract");
    btn(bar,p.button,()=>change(1),"nu-go");
    const status=node(card,"p","nu-note");
    let value=0;
    function change(action){
      try{
        const out=vm.execute(vmcode,[value,action,p.step,p.goal]);
        if(!Number.isFinite(out[0]))throw Error("Print the new count first.");
        value=out[0];number.textContent=value;
        arc.setAttribute("stroke-dasharray",Math.min(100,Math.max(0,100*value/p.goal))+" 100");
        status.textContent=out[1]?p.success:p.hint;
      }catch(e){status.textContent=e.message}
    }
    change(0);return;
  }
  if(p.mode==="site"){
    const box=node(shell,"article","nu-web"),header=node(box,"header","nu-top");
    node(header,"i","nu-dot");node(header,"span","",p.brand);node(header,"span","",p.caption);
    const grid=node(box,"div","nu-grid"),text=node(grid,"div");
    node(text,"h1","",p.title);node(text,"p","",p.body);
    const button=btn(text,p.button+"   ↘",()=>{end.open=true;end.scrollIntoView({block:"nearest",behavior:"smooth"})});
    const graphic=node(grid,"div","nu-sun");graphic.setAttribute("aria-hidden","true");
    for(let i=0;i<4;i++)node(graphic,"i");
    const end=node(box,"details","nu-bottom");
    node(end,"summary","",p.more);node(end,"p","",p.note);
    return;
  }
  if(p.mode==="code"){
    const card=node(shell,"section","nu-card");node(card,"h2","",p.title);
    const output=node(card,"pre");
    output.setAttribute("aria-live","polite");
    const run=()=>{try{const result=vm.run(p.code);output.textContent=result.length?result.join("\n"):"No printed values"}catch(e){output.textContent=e.message}};
    btn(card,"Run",run,"nu-go");run();return;
  }
  if(p.mode!=="game")throw Error("Choose a project.");
  const rules=vm.parse(p.rule),area=node(shell,"section","nu-game"),header=node(area,"div","nu-row");
  node(header,"h2","",p.title);
  const score=node(header,"span","nu-note"),canvas=node(area,"canvas","nu-board");
  canvas.width=1120;canvas.height=720;canvas.tabIndex=0;
  canvas.style.marginTop="12px";
  canvas.setAttribute("aria-label","Game board. Use arrows, WASD, touch controls or select a tile.");
  const ctx=canvas.getContext("2d"),bar=node(area,"div","nu-gamebar"),msg=node(bar,"div","nu-msg");
  msg.setAttribute("aria-live","polite");
  const controls=node(bar,"div","nu-arrows");
  let board,caught,total,turns,won,pos;
  function paint(){
    const c=ctx;c.clearRect(0,0,1120,720);
    const g=c.createLinearGradient(0,0,1010,690);g.addColorStop(0,"#202645");g.addColorStop(1,"#081423");
    c.fillStyle=g;c.fillRect(0,0,1120,720);
    const path=(x,y,w,h,r)=>{c.beginPath();c.roundRect(x,y,w,h,r)};
    const dot=(x,y,r,colour)=>{c.fillStyle=colour;c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fill()};
    for(let i=0;i<126;i++){
      const x=(i%14)*80+40,y=Math.floor(i/14)*80+40,t=board[i];
      c.save();c.translate(x,y);
      if(t===1){
        c.fillStyle="#10162f";path(-36,-32,72,72,14);c.fill();
        c.fillStyle="#3d486d";path(-36,-38,72,68,14);c.fill();
        c.fillStyle="#6679a4";path(-30,-33,60,6,3);c.fill();
      }else if(t===2){
        c.rotate(Math.PI/4);c.shadowBlur=27;c.shadowColor=ink;c.fillStyle=ink;
        path(-16,-16,32,32,6);c.fill();c.fillStyle="#fff";path(-9,-9,12,12,4);c.fill();
      }else if(t===3){
        c.strokeStyle=caught===total?ink:"#ee937d";c.lineWidth=7;
        path(-23,-28,46,57,20);c.stroke();dot(0,0,7,c.strokeStyle);
      }else dot(0,0,(i*17)%3+2,"#ffffff32");
      if(i===pos){
        dot(0,4,27,"#0006");dot(0,-3,27,"#fff");
        dot(-9,-5,4,"#12162e");dot(9,-5,4,"#12162e");
        c.strokeStyle="#12162e";c.lineWidth=3.5;c.lineCap="round";
        c.beginPath();c.arc(0,0,10,.64,2.5);c.stroke();
      }
      c.restore();
    }
    score.textContent=caught+" / "+total+" lights   ·   "+turns+" moves";
  }
  function reset(){
    board=p.cells.slice();pos=board.indexOf(4);won=false;caught=turns=0;total=board.filter(x=>x===2).length;
    msg.textContent=edit?"Paint tiles. Choose Play to test your level.":"Collect every light, then reach the gate.";
    paint();
  }
  function move(dx,dy){
    if(won||edit)return;
    const nx=pos%14+dx,ny=Math.floor(pos/14)+dy;
    if(nx<0||nx>13||ny<0||ny>8)return;
    const next=ny*14+nx,t=board[next];
    try{
      const [ok,got,finished,count]=vm.execute(rules,[t,caught,total,turns]);
      if(![ok,got,finished,count].every(Number.isFinite))throw Error("The rule must print four numbers.");
      if(ok){pos=next;if(t===2)board[next]=0;caught=got;turns=count;won=!!finished}
      msg.textContent=won?p.success:!ok&&t===3?"The gate needs every light.":caught===total?"The gate is open.":"Collect every light, then reach the gate.";
      paint();
    }catch(error){msg.textContent=error.message}
  }
  reset();
  if(!edit){
    for(const [key,x,y,col]of [["↑",0,-1,2],["←",-1,0,1],["↓",0,1,2],["→",1,0,3]]){
      const b=btn(controls,key,()=>move(x,y));b.style.gridColumn=col;
    }
    btn(bar,"Restart",reset,"nu-reset");
    shell.addEventListener("keydown",ev=>{
      const dir=({arrowup:[0,-1],w:[0,-1],arrowdown:[0,1],s:[0,1],arrowleft:[-1,0],a:[-1,0],arrowright:[1,0],d:[1,0]})[ev.key.toLowerCase()];
      if(Array.isArray(dir)){ev.preventDefault();move(...dir)}
    });
    if(!edit)canvas.focus({preventScroll:true});
  }
  let drawing=false,last=-1;
  function select(e){
    const box=canvas.getBoundingClientRect();
    const x=Math.floor(14*(e.clientX-box.left)/box.width),y=Math.floor(9*(e.clientY-box.top)/box.height);
    if(x<0||x>=14||y<0||y>=9)return;
    const i=14*y+x;if(i===last)return;last=i;
    if(edit){edit(i);reset()}
    else{
      const dx=x-pos%14,dy=y-Math.floor(pos/14);
      if(dx||dy)Math.abs(dx)>Math.abs(dy)?move(Math.sign(dx),0):move(0,Math.sign(dy));
    }
  }
  canvas.onpointerdown=e=>{
    drawing=true;last=-1;
    if(edit&&edit.begin)edit.begin();canvas.setPointerCapture(e.pointerId);select(e);
  };
  canvas.onpointermove=e=>{if(drawing&&edit)select(e)};
  canvas.onlostpointercapture=canvas.onpointerup=canvas.onpointercancel=()=>{
    if(!drawing)return;drawing=false;if(edit&&edit.end)edit.end();
  };
 }catch(e){fail(e)}
}
