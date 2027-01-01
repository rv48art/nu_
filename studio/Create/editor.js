/* nu_ Create. All tools operate on local, editable project data. */
(()=>{
"use strict";
const vm=nuMachine(PACK.tokens),$=selector=>document.querySelector(selector);
const sheet=$("#sheet"),inspector=$("#inspector"),tools=$("#tools"),modal=$("#modal"),panel=$("#panel");
const colors=["#ffffff","#141425","#97e7ed","#97e4ae","#fcc477","#ef866d","#a78bf4"];
const modes={draw:"Draw",game:"Game",app:"App",site:"Site",code:"Code"};
const icons={
 draw:"M5 18L4 22L8 21L21 8Q23 6 21 4L20 3Q18 1 16 3ZM14 5L19 10M5 18L8 21M3 3V9M0 6H6",
 game:"M6 6Q3 6 2 13L1 18Q1 23 5 20L9 16H15L19 20Q23 23 23 18L22 13Q21 6 18 6ZM5 11H10M7.5 8.5V13.5M16 12H16.1M19 9H19.1",
 app:"M4 3H10V9H4ZM14 3H20V9H14ZM4 14H10V20H4ZM17 14V20M14 17H20",
 site:"M5 3H19Q22 3 22 6V18Q22 21 19 21H5Q2 21 2 18V6Q2 3 5 3M2 9H22M6 6H6.1M9 6H9.1M7 13H16M7 17H11",
 code:"M8 6L2 12L8 18M16 6L22 12L16 18M14 3L10 21",
 help:"M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12M9 9Q9 6 12 6Q15 6 15 9C15 12 12 11 12 14M12 17V17.2",
 open:"M2 7V5Q2 3 4 3H10L13 6H20Q22 6 22 8V18Q22 21 19 21H5Q2 21 2 18ZM8 14H16L13 11M16 14L13 17",
 save:"M3 4H17L21 8V21H3ZM7 4V10H16V4M7 21V15H17V21",
 export:"M12 15V2L7 7M12 2L17 7M4 13V19Q4 21 6 21H18Q20 21 20 19V13",
 undo:"M9 5L3 11L9 17M3 11H14Q21 11 21 19",
 redo:"M15 5L21 11L15 17M21 11H10Q3 11 3 19",
 new:"M12 4V20M4 12H20",play:"M6 3L21 12L6 21Z",close:"M6 6L18 18M18 6L6 18",
 move:"M3 2L21 12L13 14L9 22Z",
 pen:"M2 17Q7 4 11 7C15 11 4 24 11 20Q15 17 21 6",
 box:"M5 4H19Q21 4 21 6V18Q21 20 19 20H5Q3 20 3 18V6Q3 4 5 4",
 circle:"M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12",
 line:"M4 20L20 4",text:"M4 7V4H20V7M12 4V20M9 20H15",
 photo:"M3 4H21V20H3ZM3 17L9 11L14 16L17 13L21 17M16 9A2 2 0 1 1 12 9A2 2 0 1 1 16 9",
 up:"M6 11L12 5L18 11M12 5V20",down:"M6 13L12 19L18 13M12 19V4",
 copy:"M9 9H21V21H9ZM4 15H3V3H15V4",trash:"M3 6H21M6 6L7 21H17L18 6M10 3H14M10 10V17M14 10V17",
 file:"M5 2H14L20 8V22H5ZM14 2V8H20M9 13H16M9 17H14"
};
const skin=document.createElement("style");skin.textContent=nuSkin()+'@font-face{font-family:NuMono;src:url('+NU_FACE+') format("truetype");font-display:swap}';document.head.append(skin);
function el(parent,tag,cls="",text=""){
 const node=document.createElement(tag);node.className=cls;node.textContent=text;parent.append(node);return node
}
function icon(node,key){
 const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg"),path=document.createElementNS(ns,"path");
 for(const [k,v]of Object.entries({viewBox:"0 0 24 24","aria-hidden":"true","stroke-width":1.65,"stroke-linecap":"round","stroke-linejoin":"round",fill:"none",stroke:"currentColor"}))svg.setAttribute(k,v);
 path.setAttribute("d",icons[key]);svg.append(path);node.prepend(svg);
}
const guard=(ok,message="This file does not describe a supported project.")=>{if(!ok)throw Error(message)};
let timer;
function notify(s){
 const t=$("#toast");clearTimeout(timer);t.hidden=false;t.textContent=String(s).slice(0,320);
 timer=setTimeout(()=>t.hidden=true,3700);
}
function report(err){notify(err.message||err)}
function action(parent,label,click,glyph="",cls=""){
 const b=el(parent,"button",cls,label);b.type="button";if(glyph)icon(b,glyph);
 b.onclick=()=>{try{const task=click();if(task?.catch)task.catch(report)}catch(e){report(e)}};return b;
}
function tool(parent,label,key,click,cls="flat"){
 const b=action(parent,"",click,key,cls);b.title=label;b.setAttribute("aria-label",label);return b
}
function group(title,parent=inspector){const g=el(parent,"section","group");if(title)el(g,"h3","",title);return g}
function note(parent,text){return el(parent,"p","note",text)}
function dialog(title){
 if(modal.open)modal.close();panel.replaceChildren();const h=el(panel,"div","heading");el(h,"h2","",title);
 tool(h,"Close","close",()=>modal.close());modal.showModal();return panel;
}
function option(parent,title,help,on){
 const b=action(parent,"",()=>{modal.close();return on()},"","option");
 el(b,"strong","",title);el(b,"small","",help);return b;
}
function sample(mode,blank=false){
 if(mode==="draw")return blank?{mode,name:"New drawing",w:960,h:620,color:"#121520",layers:[]}:Drawing.sample();
 if(mode==="app")return {mode,name:"Daily tally",title:"Water breaks",caption:"TODAY",button:"Add a glass",hint:"Take a moment to drink some water.",success:"Goal reached. Well done.",color:"#9ee8d7",goal:8,step:1,rule:PACK.rules.Tally};
 if(mode==="site")return {mode,name:"The field guide",brand:"Outside Journal",title:"Further\ninto the hills.",caption:"Issue 01",button:"Read the story",body:"Walking routes, sketchbook pages and quiet places to stop along the way.",more:"A day above the valley",note:"We crossed the bridge before sunrise. By the time the mist lifted, the track had led us through the pines and onto the ridge.",color:"#75aba1"};
 if(mode==="code")return {mode,name:"First program",title:"My nu_ program",color:"#95e5c4",code:blank?"push 1\nprint\nhalt\n":PACK.rules.Launch};
 const cells=Array(126).fill(0);
 if(!blank){
  for(const [x,y,w,h] of [[2,0,1,3],[2,4,1,3],[4,2,3,1],[5,4,1,4],[8,1,1,4],[7,6,4,1],[10,2,3,1],[11,4,1,3],[2,8,2,1]]){
    for(let i=0;i<h;i++)for(let j=0;j<w;j++)cells[(y+i)*14+x+j]=1;
  }
  for(const i of [1*14+5,3*14+12,7*14+1,7*14+9])cells[i]=2;
 }
 cells[0]=4;cells[125]=3;
 return {mode,name:blank?"My level":"Lantern trail",title:"Lantern trail",success:"Every light is home!",color:"#9ff3cf",rule:PACK.rules.Trail,cells};
}
function valid(p){
 guard(p&&typeof p==="object"&&!Array.isArray(p)&&Object.hasOwn(modes,p.mode)&&typeof p.name==="string"&&p.name.length<=40);
 guard(typeof p.color==="string"&&/^#[a-f0-9]{6}$/i.test(p.color));
 const template=sample(p.mode);
 for(const key of Object.keys(template)){
  guard(Object.hasOwn(p,key)&&typeof p[key]===typeof template[key]);
  if(typeof p[key]==="string")guard(p[key].length<=((key==="code"||key==="rule")?262144:6000));
 }
 if(p.mode==="draw")Drawing.validate(p,vm);
 if(p.mode==="game"){
  guard(Array.isArray(p.cells)&&p.cells.length===126&&p.cells.every(t=>Number.isInteger(t)&&t>=0&&t<=4));
  for(const id of [3,4])guard(p.cells.filter(x=>x===id).length===1,"A level needs one start and one gate.");
 }
 if(p.mode==="app")guard([p.step,p.goal].every(n=>Number.isInteger(n)&&n>=1&&n<=1000000));
 return p;
}
function pathCheck(p){
 const seen=new Set([p.cells.indexOf(4)]),pending=[...seen];
 while(pending.length){
  const k=pending.pop();
  for(const j of [k-1,k+1,k-14,k+14]){
   if(j<0||j>=126||seen.has(j)||Math.abs(j%14-k%14)>1||p.cells[j]===1)continue;
   seen.add(j);if(p.cells[j]!==3)pending.push(j);
  }
 }
 return !p.cells.some((v,i)=>(v===2||v===3)&&!seen.has(i));
}
const pages=new Map();
let current,mode="draw",p,playing=false,art=null,dirtyTimer=0,tile=1;
const settings={selected:-1,tool:"move",paint:"#ffffff",solid:true,text:"A new layer",textSize:40,width:7};
function draft(){
 if(pauseDraft||!p)return;
 clearTimeout(dirtyTimer);
 try{
  const s=JSON.stringify(p);
  if(s.length>1500000){localStorage.removeItem("nu-create/"+mode);return}
  localStorage.setItem("nu-create/"+mode,s);
 }catch(e){}
}
function remember(){
 const raw=JSON.stringify(p);
 if(current.undo.at(-1)!==raw){
  current.undo.push(raw);
  if(current.undo.length>32)current.undo.shift();
  if(current.undo.reduce((n,x)=>n+x.length,0)>6000000)current.undo=current.undo.slice(-2);
 }
 current.redo.length=0;mark();
}
function mark(){
 current.changed=true;$("#state").textContent="Edited";
 $("#undo").disabled=!current.undo.length;$("#redo").disabled=!current.redo.length;
 clearTimeout(dirtyTimer);dirtyTimer=setTimeout(draft,440);
}
function undo(redo=false){
 const from=redo?current.redo:current.undo,to=redo?current.undo:current.redo;
 if(!from.length)return;
 to.push(JSON.stringify(p));p=current.p=JSON.parse(from.pop());mark();settings.selected=-1;playing=false;render();
}
function select(modeName,next=null){
 if(current)draft();
 mode=modeName;
 if(!pages.has(mode)||next){
  let loaded=next,changed=false;
  if(!loaded){
   try{const json=localStorage.getItem("nu-create/"+mode);if(json){const data=valid(JSON.parse(json));if(data.mode===mode){loaded=data;changed=true}}}catch(e){}
  }
  const old=pages.get(mode);
  pages.set(mode,{p:loaded||sample(mode),undo:next&&old?[JSON.stringify(old.p)]:[],redo:[],changed});
 }
 current=pages.get(mode);p=current.p;settings.selected=-1;settings.tool="move";playing=false;
 render();if(next)draft();
}
function field(parent,key,text,opts={}){
 const label=el(parent,"label","field",text),node=el(label,opts.multi?"textarea":"input");
 const obj=opts.obj||p;
 const number=typeof obj[key]==="number";
 if(number){node.type="number";node.min=opts.min??1;node.max=opts.max??1000000;node.step=1}
 else node.maxLength=opts.max|| (opts.multi?2000:100);
 node.value=obj[key];node.autocomplete="off";
 node.onfocus=()=>node.dataset.start=String(obj[key]);
 node.oninput=()=>{
  const n=number?node.valueAsNumber:node.value;
  if(number&&(!Number.isInteger(n)||n<+node.min||n>+node.max))return;
  if(!node.dataset.edited){remember();node.dataset.edited="1"}
  obj[key]=n;mark();(opts.after||preview)();
 };
 node.onblur=()=>{node.value=obj[key];delete node.dataset.edited};
 return node;
}
function palette(parent,title,value,fn){
 const row=el(parent,"div","between");
 const text=el(row,"label","pair",title),input=el(text,"input");input.type="color";input.value=value;
 const hex=el(row,"span","num",value.toUpperCase());
 const pick=el(parent,"div","palette");
 const apply=c=>{input.value=c;hex.textContent=c.toUpperCase();fn(c);for(const b of pick.children)b.classList.toggle("current",b.title===c)};
 input.onchange=()=>apply(input.value);
 for(const c of colors){
  const tile=action(pick,"",()=>apply(c));tile.style.background=c;tile.title=c;tile.setAttribute("aria-label","Choose "+c);tile.classList.toggle("current",value===c);
 }
}
function drawTools(){
 tools.replaceChildren();
 for(const [key,name]of Object.entries({move:"Select and move",pen:"Freehand pen",line:"Line",box:"Rectangle",circle:"Ellipse",text:"Text",photo:"Add image"})){
  const b=tool(tools,name,key,()=>{
    if(key==="photo"){requestDocument(true);return}
    settings.tool=key;if(key!=="move")settings.selected=-1;
    render();
  });
  b.classList.toggle("active",settings.tool===key);b.setAttribute("aria-pressed",settings.tool===key);
 }
}
function drawPanel(){
 inspector.replaceChildren();
 const selected=p.layers[settings.selected];
 const g=group("");
 const h=el(g,"div","heading");el(h,"h2","",selected?({text:"Text",photo:"Photo",circle:"Ellipse",box:"Rectangle",line:"Line",pen:"Stroke",stars:"Stars",polygon:"Shape"})[selected.type]:({move:"Canvas",box:"Rectangle",circle:"Ellipse",pen:"Pen",text:"Text",line:"Line"})[settings.tool]);
 if(selected)tool(h,"Deselect","close",()=>{settings.selected=-1;settings.tool="move";render()});
 if(settings.tool==="move"&&!selected){
  const pair=el(g,"div","row");
  for(const [key,name]of [["w","Width"],["h","Height"]])field(pair,key,name,{min:32,max:4096,after:()=>{replacePaper();hint()}});
  palette(g,"Background",p.color,c=>{remember();p.color=c;art.redraw()});
  note(g,"Choose a layer or draw on the canvas. Drag with Select to move a layer.");
 }else{
  const s=selected||settings,kind=selected?.type||settings.tool;
  if(kind==="text"){
    field(g,"text","Text",{obj:s,max:300,after:()=>{settings.text=s.text;art.redraw()}});
    field(g,selected?"size":"textSize","Text size",{obj:s,min:6,max:500,after:()=>{settings.textSize=selected?s.size:s.textSize;art.redraw()}});
  }
  if(kind!=="photo"){
    palette(g,"Colour",selected?s.color:s.paint,c=>{if(selected){remember();s.color=c}settings.paint=c;art.redraw()});
    if(["circle","box","polygon"].includes(kind)){
      const row=el(g,"label","pair","Fill shape");const tick=el(row,"input");tick.type="checkbox";tick.checked=selected?s.fill:settings.solid;
      tick.onchange=()=>{if(selected){remember();s.fill=tick.checked}settings.solid=tick.checked;art.redraw();drawPanel()};
    }
    const filled=selected?s.fill:settings.solid;
    if(["line","pen","stars"].includes(kind)||!filled&&kind!=="text"){
     field(g,selected?"size":"width","Stroke width",{obj:s,min:1,max:180,after:()=>{settings.width=selected?s.size:s.width;art.redraw()}});
    }
  }
  if(selected){
   if(["photo","circle","box","line"].includes(kind)){
    const pair=el(g,"div","row");
    for(const [key,name]of [["w","Width"],["h","Height"]])field(pair,key,name,{obj:s,min:kind==="photo"?1:-8192,max:8192,after:()=>art.redraw()});
   }
   const row=el(g,"div","row");
   const idx=settings.selected;
   const shift=delta=>{
     remember();p.layers.splice(idx,1);p.layers.splice(idx+delta,0,s);settings.selected+=delta;render();
   };
   tool(row,"Bring forward","up",()=>shift(1),"").disabled=idx===p.layers.length-1;
   tool(row,"Send backward","down",()=>shift(-1),"").disabled=idx===0;
   tool(row,"Duplicate","copy",()=>{
     if(p.layers.length>=256)throw Error("The layer limit is 256.");
     remember();const twin=JSON.parse(JSON.stringify(s));twin.x+=12;twin.y+=12;
     p.layers.push(twin);settings.selected=p.layers.length-1;settings.tool="move";render()
   },"");
   tool(row,"Remove layer","trash",removeLayer,"danger");
   action(g,"Select and move",()=>{settings.tool="move";render()},"move").hidden=settings.tool==="move";
  }else note(g,kind==="text"?"Tap to place the text on your drawing.":"Draw with a finger, stylus or mouse.");
 }
 const layers=group("Layers   ·   "+p.layers.length),list=el(layers,"div","layers");
 for(let i=p.layers.length-1;i>=0;i--){
  const s=p.layers[i],b=action(list,"",()=>{settings.selected=i;settings.tool="move";render()},"","layer");
  b.classList.toggle("selected",settings.selected===i);
  el(b,"i").style.background=s.color;
  el(b,"span","",s.type==="text"?s.text:({polygon:"Shape",stars:"Stars",circle:"Ellipse",pen:"Pen",line:"Line",photo:"Photo",box:"Rectangle"})[s.type]+"  "+(i+1));
 }
 if(!p.layers.length)note(layers,"Your first shape will appear here.");
 hint();
}
function hint(){
 $("#hint").textContent=mode==="draw"?p.w+" × "+p.h+" px   ·   "+(settings.selected<0?"No selection":"Layer "+(settings.selected+1)):"";
}
function removeLayer(){
 if(mode!=="draw"||!p.layers[settings.selected])return;
 remember();p.layers.splice(settings.selected,1);settings.selected=-1;render();
}
function replacePaper(){
 if(art)art.disconnect();sheet.replaceChildren();
 art=Drawing.attach(sheet,p,settings,remember,error=>{if(error)notify(error);else{drawPanel();hint()}});
}
async function addImage(file,bytes=null){
 if(!file&&!bytes)return;
 const owner=p;guard(mode==="draw"&&p.layers.length<256,"Select Draw to add an image.");
 const blob=bytes||file;
 guard(blob.size<=8*1024*1024&&["image/jpeg","image/png","image/webp"].includes(blob.type),"Choose a JPEG, PNG or WebP up to 8 MiB.");
 const image=await createImageBitmap(blob);
 try{
  guard(image.width*image.height<=24000000,"Choose a picture up to 24 megapixels.");
  const scale=Math.min(1,1800/image.width,1800/image.height);
  const c=document.createElement("canvas");c.width=Math.max(1,Math.floor(image.width*scale));c.height=Math.max(1,Math.floor(image.height*scale));
  c.getContext("2d").drawImage(image,0,0,c.width,c.height);
  const url=c.toDataURL("image/webp",.9);
  guard(url.length<=5e6&&JSON.stringify(p).length+url.length<7e6,"Select a smaller picture for this project.");
  const k=Math.min(p.w/c.width,p.h/c.height);
  if(p!==owner)return;
  remember();p.layers.push(Drawing.shape("photo","#ffffff",{x:Math.round((p.w-c.width*k)/2),y:Math.round((p.h-c.height*k)/2),w:Math.round(c.width*k),h:Math.round(c.height*k),url}));
  settings.selected=p.layers.length-1;settings.tool="move";render()
 }finally{image.close()}
}
function gameTools(){
 tools.replaceChildren();if(playing)return;
 for(const [i,name]of ["Floor","Wall","Light","Gate","Start"].entries()){
  const b=action(tools,name,()=>{tile=i;gameTools()},"","tile flat");
  b.classList.toggle("active",i===tile);b.setAttribute("aria-pressed",i===tile);
 }
}
function levelStatus(){
 const status=$("#level-check");if(!status)return;
 const ok=pathCheck(p);
 status.textContent=ok?"Route checked. All lights and the gate are reachable.":"A wall or the gate blocks the route. Open a path before sharing.";
 status.classList.toggle("alert",!ok);
}
function editRule(){
 const owner=p;
 const d=dialog(mode==="game"?"Level rules in nu_":"App logic in nu_");
 note(d,mode==="game"?"Inputs are the next tile, lights collected, lights needed and turn count. Print pass, new lights, win and new turns.":"Inputs are count, action, step and goal. Print the new count and whether the goal was met.");
 const code=el(d,"textarea");code.setAttribute("aria-label","Edit rule");code.value=p.rule;code.maxLength=262144;code.spellcheck=false;
 const status=note(d,"The portable VM limits each action to 80,000 steps.");
 const row=el(d,"div","row");
 action(row,"Reset rule",()=>code.value=PACK.rules[mode==="game"?"Trail":"Tally"]);
 action(row,"Apply",()=>{
  try{
   const program=vm.parse(code.value),len=mode==="game"?4:2;
   for(const a of [0,1,2,3,4]){
     const result=vm.execute(program,[a,1,2,4]);
     guard(result.length===len&&result.every(Number.isFinite),"Print "+len+" numbers per action.");
   }
   if(owner!==p)return;
   remember();p.rule=code.value;modal.close();render();
  }catch(e){status.classList.add("alert");status.textContent=e.message}
 },"","solid");
}
function livePanel(){
 inspector.replaceChildren();
 const g=group("");
 el(g,"h2","",mode==="site"?"Web page":mode==="game"?"Level":"Counter app");
 if(mode==="site"){
  field(g,"brand","Name");field(g,"caption","Edition");field(g,"title","Headline",{multi:true});
  field(g,"body","Introduction",{multi:true});field(g,"button","Button");field(g,"more","Section title");field(g,"note","Story",{multi:true,max:6000});
 }else if(mode==="app"){
  field(g,"title","Title");field(g,"caption","Label");field(g,"button","Button");
  const pair=el(g,"div","row");field(pair,"goal","Goal");field(pair,"step","Step");
  field(g,"hint","Hint");field(g,"success","Success text");
 }else{
  field(g,"title","Game title");field(g,"success","Finish message");
  const el=note(g,"");el.id="level-check";levelStatus();
  note(g,"Paint a continuous path with Floor. Choose Start or Gate to move it. Collect the lights and reach the gate.");
 }
 const paletteBox=group("");
 palette(paletteBox,"Accent",p.color,c=>{remember();p.color=c;preview()});
 if(mode!=="site"){
  const rules=group("Logic");
  action(rules,"Edit nu_ rules",editRule,"code");
  note(rules,"The rules in this project run in the preview and in the exported app.");
 }
}
function codePanel(){
 const main=group("");el(main,"h2","","Program");
 field(main,"title","Export title",{after:()=>{}});
 const out=el(main,"pre","console","Choose Run to see the output.");out.id="result";out.setAttribute("aria-live","polite");
 action(main,"Run program",runCode,"play","solid");
 const source=el(sheet,"textarea");source.id="editor";source.value=p.code;source.wrap="off";source.maxLength=262144;
 source.spellcheck=false;source.autocomplete="off";source.autocapitalize="off";source.setAttribute("aria-label","nu_ source");
 let last=0;
 source.oninput=()=>{
   if(performance.now()-last>800||!last)remember();
   last=performance.now();p.code=source.value;mark();
   out.classList.remove("alert");out.textContent="Changed. Run to update the result.";
 };
 source.onkeydown=e=>{
  if(e.key==="Tab"){e.preventDefault();source.setRangeText("    ",source.selectionStart,source.selectionEnd,"end");source.dispatchEvent(new Event("input"))}
  if((e.ctrlKey||e.metaKey)&&e.key==="Enter"){e.preventDefault();runCode()}
 };
 const ref=group("Language");
 note(ref,"Use the command names or nu_ glyphs. This editor supports 59 commands and the 25 aliases. Numbers use JavaScript’s safe integer and finite decimal range.");
 action(ref,"Command reference",()=>{
   const d=dialog("nu_ commands");
   note(d,"Add one instruction per line. Put text in double quotes. Select any command to insert its name.");
   const rows=el(d,"div","row wrap");
   for(const [id,name]of Object.entries(PACK.names)){
     const token=name==="const"?"push":name;
     action(rows,token,()=>{
       const args={1:" 1",2:" 0",3:" 0",12:" next",13:" next",14:" function",16:" 2"};
       source.setRangeText((source.selectionStart&&source.value[source.selectionStart-1]!=="\n"?"\n":"")+token+(args[id]||"")+"\n",source.selectionStart,source.selectionEnd,"end");
       modal.close();source.dispatchEvent(new Event("input"));source.focus();
     });
   }
 },"code");
 action(ref,"Load example",()=>{remember();p.code=PACK.rules.Launch;render()});
}
function runCode(){
 const out=$("#result");if(!out)return;
 try{
   const result=vm.run(p.code);out.classList.remove("alert");out.textContent=result.length?result.join("\n"):"No printed values";
 }catch(e){out.classList.add("alert");out.textContent=e.message}
 if(innerWidth<=770)out.scrollIntoView({block:"nearest"});
}
function swapTile(i){
 if(p.cells[i]===tile)return;
 if(tile===3||tile===4){const prev=p.cells.indexOf(tile);p.cells[prev]=p.cells[i]===3||p.cells[i]===4?p.cells[i]:0}
 else if(p.cells[i]===3||p.cells[i]===4)return;
 p.cells[i]=tile;
}
swapTile.begin=remember;swapTile.end=()=>{mark();levelStatus()};
function preview(){
 if(["app","site","game"].includes(mode))nuExperience(sheet,p,vm,mode==="game"&&!playing?swapTile:null);
}
function render(){
 if(art)art.disconnect();art=null;inspector.replaceChildren();tools.replaceChildren();sheet.replaceChildren();
 $("#title").value=p.name;$("#state").textContent=current.changed?"Edited":"";
 $("#undo").disabled=!current.undo.length;$("#redo").disabled=!current.redo.length;
 for(const button of $("#nav").querySelectorAll("[data-mode]")){
   const active=mode===button.dataset.mode;
   button.classList.toggle("active",active);button.setAttribute("aria-pressed",active);
 }
 const test=$("#test");test.hidden=!(mode==="game"||mode==="code");
 test.textContent=mode==="code"?"Run":playing?"Edit":"Play";icon(test,playing?"draw":"play");
 sheet.className=mode==="draw"?"design":mode==="code"?"":"live";hint();
 if(mode==="draw"){drawTools();replacePaper();drawPanel()}
 else if(mode==="code")codePanel();
 else{if(mode==="game")gameTools();livePanel();preview()}
}
function standalone(doc){
 valid(doc);
 const safe=x=>JSON.stringify(x).replaceAll("<","\\u003c").replaceAll(">","\\u003e").replaceAll("&","\\u0026");
 const appCode=nuMachine.toString()+"\n"+nuExperience.toString()+"\nnuExperience(document.getElementById('root'),"+safe(doc)+",nuMachine("+safe(PACK.tokens)+"));";
 return '<!doctype html><html lang="en"><head><meta charset="utf-8">'+
 '<meta name="viewport" content="width=device-width, initial-scale=1">'+
 '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; font-src data:; img-src data:; form-action \'none\'; base-uri \'none\'">'+
 '<title>nu_ Create</title><style>@font-face{font-family:NuMono;src:url('+NU_FACE+') format("truetype")}' +
 'body{margin:0;background:#090a0d;color:white}main{display:flex;min-height:100vh;min-height:100dvh}'+nuSkin()+'</style></head>'+
 '<body><main id="root"></main><script>'+appCode+'document.title='+safe(doc.title||doc.name)+';</script></body></html>';
}
let channel=null,pending=null;
window.addEventListener("message",e=>{
 if(location.origin!=="https://create.nu.invalid"||e.data!=="nu_ export"||e.ports.length!==1||channel)return;
 channel=e.ports[0];
 channel.onmessage=event=>{
   if(typeof event.data==="string"&&event.data.startsWith("{")){
    try{
     const incoming=JSON.parse(event.data);
     if(incoming.error){notify(incoming.error);return}
     if(!incoming.name||!incoming.content||incoming.content.length>11200000)throw Error("Choose a smaller local file.");
     const bytes=Uint8Array.from(atob(incoming.content),c=>c.charCodeAt(0));
     const ext=incoming.name.toLowerCase().split(".").pop();
     const file=new File([bytes],incoming.name,{type:({jpg:"image/jpeg",jpeg:"image/jpeg",png:"image/png",webp:"image/webp"})[ext]||"application/octet-stream"});
     (incoming.photo?addImage(file):openFile(file)).catch(report);
    }catch(error){report(error)}
    return;
   }
   if(!pending||!["saved","cancelled","failed"].includes(event.data))return;
   const dest=pending;pending=null;
   if(event.data==="saved")dest.resolve();else dest.reject(Error(event.data==="cancelled"?"Save cancelled.":"Save failed. Choose another destination."));
 };
 channel.start();
});
const types={json:"application/json",nu:"text/plain",svg:"image/svg+xml",png:"image/png",html:"text/html",nufile:"application/x-nu-file",nuimg:"image/x-nu-image",nuapp:"application/x-nu-program"};
async function saveData(name,ext,content){
 const file=NuPack.title(name)+"."+ext;
 const raw=typeof content==="string"?NuPack.bytes(content):content;
 guard(raw.byteLength>0&&raw.byteLength<=NuPack.limit+1024,"The export exceeds 8 MiB. Reduce the project size.");
 if(location.origin==="https://create.nu.invalid"){
   guard(channel,"The Android save dialog is starting. Try again in a moment.");
   guard(!pending,"Complete the previous save first.");
   const data=await new Promise((resolve,reject)=>{
    const reader=new FileReader();reader.onload=()=>resolve(reader.result.split(",")[1]);reader.onerror=()=>reject(Error("Could not encode the project."));
    reader.readAsDataURL(new Blob([raw]));
   });
   await new Promise((resolve,reject)=>{pending={resolve,reject};try{channel.postMessage(JSON.stringify({name:file,content:data}))}catch(e){pending=null;reject(e)}});
   notify("Saved "+file);
 }else{
   const url=URL.createObjectURL(new Blob([raw],{type:types[ext]||"application/octet-stream"}));
   const a=el(document.body,"a");a.download=file;a.href=url;a.rel="noopener";a.click();a.remove();
   setTimeout(()=>URL.revokeObjectURL(url),60000);notify("Download requested   ·   "+file);
 }
}
function projectText(doc=p){return JSON.stringify({format:"nu_/create",version:1,project:valid(doc)})}
async function saveProject(){
 const owner=p,raw=projectText(owner),result=await NuPack.wrap(owner.name,"json",raw);
 await saveData(owner.name,"nufile",result);
 if(owner===p&&projectText(p)===raw){
  current.changed=false;$("#state").textContent=channel?"Saved":"Download requested";draft();
 }
}
function doExport(){
 const doc=valid(JSON.parse(JSON.stringify(p)));
 const d=dialog("Export "+modes[mode].toLowerCase());
 const write=(ext,raw)=>saveData(doc.name,ext,raw);
 const wrap=async(ext,raw)=>{const bytes=await NuPack.wrap(doc.name,ext,raw);return write(PACK.suffix[PACK.types[ext]],bytes)};
 if(mode==="draw"){
  option(d,"PNG image","A full-size picture at "+doc.w+" × "+doc.h+" pixels.",async()=>write("png",await Drawing.bitmap(doc)));
  option(d,"SVG drawing","Scalable shapes, lines and embedded images.",()=>write("svg",Drawing.vector(doc)));
  option(d,"nu_ image   .nuimg","A PNG inside a nu_ file.",async()=>wrap("png",await Drawing.bitmap(doc)));
 }else{
  if(mode==="game"&&!pathCheck(doc))note(d,"The gate or a light is unreachable. You can save the project while you adjust the map.");
  const ready=()=>{
    if(mode==="game")guard(pathCheck(doc),"Open a path to the gate and all lights before exporting.");
    if(doc.mode!=="site")vm.parse(doc.mode==="code"?doc.code:doc.rule);
    return standalone(doc)
  };
  if(mode==="code")option(d,"nu_ source   .nu","Open this program in Studio.",()=>write("nu",doc.code));
  option(d,"Offline HTML","A complete local page with its own code, artwork and fonts.",()=>write("html",ready()));
  option(d,"nu_ program   .nuapp",mode==="code"?"Source code inside a nu_ program file.":"An offline HTML application inside a nu_ file.",()=>mode==="code"?wrap("nu",doc.code):wrap("html",ready()));
  if(mode==="game"||mode==="app")option(d,"nu_ rules   .nu","Edit the program behind this project in Studio.",()=>write("nu",doc.rule));
 }
 option(d,"Editable JSON","Project data for another editor or a plain text backup.",()=>write("json",projectText(doc)));
 note(d,"Use Save for a .nufile project you can reopen here.");
}
async function openFile(file){
 if(!file)return;
 guard(file.size<=NuPack.limit+1024,"Choose a file up to 8 MiB.");
 const ext0=file.name.toLowerCase().split(".").pop();
 let ext=ext0,bytes=new Uint8Array(await file.arrayBuffer()),name=file.name.replace(/\.[^.]+$/,"");
 if(PACK.files.includes(ext)){
  const decoded=await NuPack.unwrap(bytes,ext);ext=decoded.ext;bytes=decoded.data;name=decoded.name;
 }
 if(["png","webp","jpg","jpeg"].includes(ext)){
  if(mode!=="draw")select("draw");
  return addImage(null,new Blob([bytes],{type:ext==="png"?"image/png":ext==="webp"?"image/webp":"image/jpeg"}));
 }
 let doc;
 if(ext==="nu"||ext==="txt"){
  const source=NuPack.read(bytes).replace(/^\uFEFF/,"");
  guard(!source.includes("\0")&&source.length<=262144,"Choose nu_ text up to 256 KiB.");
  doc={...sample("code"),code:source,title:NuPack.title(name),name:NuPack.title(name)};
 }else{
  guard(ext==="json","Open a Create project, picture or nu_ source. Use nu_ Files for other formats.");
  const data=JSON.parse(NuPack.read(bytes));
  guard(data?.format==="nu_/create"&&data?.version===1,"Choose a nu_ Create project.");
  doc=valid(data.project);
 }
 select(doc.mode,doc);notify("Opened "+doc.name+". Undo restores the previous project.");
}
function instructions(){
 const d=dialog("Create offline");
 for(const [name,text]of [
  ["Draw","Select and move a layer. Draw with touch or a pointer. Add pictures using the landscape icon. Save layers as a project or export PNG and SVG."],
  ["Game","Paint a path, walls and lights. Place Start and Gate, then choose Play. Use arrows, WASD, the touch controls or tap the map."],
  ["App","Change the goal, labels and colours in the tally app. Use Edit nu_ rules to change its behaviour."],
  ["Site","Write a responsive single-page story. Edit the heading, button and expandable section. Export a complete HTML page."],
  ["Code","Use nu_ to write a program. Press Ctrl + Enter or Run. Export .nu source or make a portable HTML app."],
  ["Files","Open reads .nufile projects, JSON, nu_ code, PNG, JPEG, WebP and matching nu_ copies. Save keeps editable layers and logic. Export makes formats for other software."],
  ["Privacy","Work stays in this app or browser. A small draft for each workspace can be stored on this device. Save a copy before closing. No content is sent to a server."]]){
   el(d,"h3","",name);note(d,text)
 }
 action(d,"Clear local drafts",()=>{
  clearTimeout(dirtyTimer);
  try{for(const key of Object.keys(modes))localStorage.removeItem("nu-create/"+key);pauseDraft=true;modal.close();notify("Local draft storage paused until next launch. Saved files are unchanged.")}catch(e){report(e)}
 },"","danger");
}
let pauseDraft=false;
for(const node of document.querySelectorAll("[data-glyph]"))icon(node,node.dataset.glyph);
for(const [key,name]of Object.entries(modes)){
 const button=action($("#nav"),name,()=>select(key),key,"flat");button.dataset.mode=key;
}
action($("#nav"),"Help",instructions,"help","flat");
$("#title").onfocus=()=>delete $("#title").dataset.edited;
$("#title").oninput=e=>{
 if(!e.target.dataset.edited){remember();e.target.dataset.edited="1"}
 p.name=e.target.value;mark()
};
$("#title").onblur=e=>{p.name=e.target.value=p.name.trim()||"My project"};
$("#undo").onclick=()=>undo(false);$("#redo").onclick=()=>undo(true);
$("#new").onclick=()=>{
 const d=dialog("New "+modes[mode].toLowerCase());
 option(d,"Start fresh","Undo can restore your current project.",()=>select(mode,sample(mode,true)));
 if(mode==="draw"||mode==="game"||mode==="code")option(d,"Open example","Restore the editable starter.",()=>select(mode,sample(mode,false)));
};
$("#test").onclick=()=>{if(mode==="code")runCode();else{playing=!playing;render()}};
function requestDocument(photo){
 if(location.origin==="https://create.nu.invalid"){
   if(!channel){notify("Starting the document picker. Try again shortly.");return}
   channel.postMessage(photo?"photo":"open");
 }else $(photo?"#photo":"#import").click();
}
$("#open").onclick=()=>requestDocument(false);
$("#import").onchange=async e=>{try{await openFile(e.target.files[0])}catch(err){report(err)}finally{e.target.value=""}};
$("#photo").onchange=async e=>{try{await addImage(e.target.files[0])}catch(err){report(err)}finally{e.target.value=""}};
$("#save").onclick=()=>saveProject().catch(report);
$("#export").onclick=()=>{try{doExport()}catch(e){report(e)}};
document.addEventListener("keydown",ev=>{
 if(modal.open)return;
 const key=ev.key.toLowerCase(),modifier=ev.metaKey||ev.ctrlKey;
 if(modifier&&key==="s"){ev.preventDefault();saveProject().catch(report);return}
 if(modifier&&key==="o"){ev.preventDefault();$("#open").click();return}
 if(ev.target.matches("input,textarea,select"))return;
 if(modifier&&["y","z"].includes(key)){ev.preventDefault();undo(key==="y"||ev.shiftKey)}
 if(key==="delete"||key==="backspace"){ev.preventDefault();removeLayer()}
 if(key==="escape"&&playing){playing=false;render()}
});
window.addEventListener("pagehide",draft);
document.addEventListener("visibilitychange",()=>{if(document.hidden)draft()});
const initial=location.hash.slice(1);
select(Object.hasOwn(modes,initial)?initial:"draw");
window.nuCloseTransient=()=>{if(modal.open){modal.close();return true}if(playing){playing=false;render();return true}draft();return false};
document.documentElement.dataset.ready="1";
})();
