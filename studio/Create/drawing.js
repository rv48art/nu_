/* Editable vector layers. Imported data can only produce this fixed vocabulary. */
const Drawing=(()=>{
 "use strict";
 const ns="http://www.w3.org/2000/svg";
 const create=(parent,tag,attrs)=>{
   const el=document.createElementNS(ns,tag);
   for(const [key,val]of Object.entries(attrs))el.setAttribute(key,val);
   if(parent)parent.append(el);return el;
 };
 const shape=(type,color,values={})=>({type,color,x:0,y:0,w:1,h:1,size:6,fill:true,points:[],...values});
 function sample(){
   const layers=[],add=(...args)=>layers.push(shape(...args));
   const polygon=(color,points)=>add("polygon",color,{points});
   const label=(text,x,y,size,color)=>add("text",color,{x,y,size,text});
   add("circle","#ffb469",{x:433,y:105,w:289,h:289});
   add("circle","#171833",{x:388,y:66,w:289,h:289});
   const stars=[];
   for(let i=0;i<38;i++){
    const x=22+((29+i*593)%910),y=18+((19+i*127)%292);
    if((x-580)**2+(y-246)**2<163**2||y<85&&x<315)continue;
    stars.push([x,y]);
   }
   add("stars","#f9dcad",{points:stars,size:3});
   polygon("#584682",[[0,307],[70,251],[131,296],[198,234],[285,327],[415,232],[512,338],[677,362],[758,264],[795,281],[839,239],[960,311],[960,620],[0,620]]);
   polygon("#8b639b",[[0,385],[153,321],[220,346],[320,270],[416,376],[514,337],[567,287],[661,366],[787,306],[910,367],[960,331],[960,620],[0,620]]);
   polygon("#eb8d7e",[[0,443],[145,377],[271,395],[406,349],[534,399],[690,361],[811,355],[960,412],[960,620],[0,620]]);
   polygon("#f7b886",[[0,426],[960,426],[960,620],[0,620]]);
   polygon("#352853",[[0,323],[180,381],[354,418],[513,433],[465,453],[297,468],[356,499],[0,583]]);
   polygon("#201b3d",[[960,324],[814,386],[694,411],[586,443],[739,474],[754,480],[512,522],[960,605]]);
   polygon("#130f2c",[[0,427],[156,467],[295,479],[517,504],[624,532],[727,555],[960,510],[960,620],[0,620]]);
   polygon("#ffbd92",[[499,426],[641,426],[578,444],[571,454],[695,477],[462,498],[568,517],[622,587],[530,540],[409,498],[660,476],[536,456],[595,437]]);
   label("NIGHTFALL",46,67,31,"#fbdfb1");
   label("01    /    The violet valley",46,579,18,"#fbdfb1");
   return {mode:"draw",name:"Violet valley",color:"#171833",w:960,h:620,layers};
 }
 function validate(p,vm){
   const check=b=>{if(!b)throw Error("Check the drawing dimensions and layer data.")};
   const num=n=>Number.isFinite(n)&&Math.abs(n)<=100000;
   const color=c=>typeof c==="string"&&/^#[a-fA-F0-9]{6}$/.test(c);
   check(Array.isArray(p.layers)&&Number.isInteger(p.w)&&Number.isInteger(p.h)&&color(p.color));
   check(vm.run(PACK.rules.Project,[Math.max(0,p.layers.length-1),p.w,p.h])[0]===1);
   let points=0;
   for(const s of p.layers){
     check(s&&["box","circle","line","pen","text","polygon","stars","photo"].includes(s.type)&&color(s.color));
     check([s.x,s.y,s.w,s.h,s.size].every(num)&&s.size>0&&s.size<=600&&typeof s.fill==="boolean");
     check(Array.isArray(s.points)&&s.points.every(a=>Array.isArray(a)&&a.length===2&&a.every(num)));
     if(s.type==="text")check(typeof s.text==="string"&&s.text.length<=300);
     if(s.type==="photo")check(typeof s.url==="string"&&/^data:image\/(?:jpeg|png|webp);base64,[A-Za-z0-9+/]+={0,2}$/.test(s.url)&&s.url.length<=5e6);
     points+=s.points.length;
   }
   check(points<=120000);
 }
 function layer(s,parent){
   const g=create(parent,"g",{transform:"translate("+s.x+" "+s.y+")"});
   const solid=s.fill&&!["pen","line"].includes(s.type),style={fill:solid?s.color:"none",stroke:solid?"none":s.color,"stroke-width":s.size,"stroke-linecap":"round","stroke-linejoin":"round"};
   if(s.type==="circle")create(g,"ellipse",{cx:s.w/2,cy:s.h/2,rx:Math.abs(s.w)/2,ry:Math.abs(s.h)/2,...style});
   else if(s.type==="box")create(g,"rect",{x:Math.min(0,s.w),y:Math.min(0,s.h),width:Math.abs(s.w),height:Math.abs(s.h),rx:Math.min(12,Math.abs(s.w)/5,Math.abs(s.h)/5),...style});
   else if(s.type==="line")create(g,"line",{x1:0,y1:0,x2:s.w,y2:s.h,...style});
   else if(s.type==="text"){
     const el=create(g,"text",{"font-family":"NuMono, monospace","font-size":s.size,fill:s.color});el.textContent=s.text;
   }else if(s.type==="stars")s.points.forEach(([cx,cy],i)=>create(g,"circle",{cx,cy,r:s.size*(.3+(i%4)/5),fill:s.color}));
   else if(s.type==="photo")create(g,"image",{x:0,y:0,width:Math.abs(s.w),height:Math.abs(s.h),preserveAspectRatio:"xMidYMid meet",href:s.url});
   else create(g,s.type==="pen"?"polyline":"polygon",{points:s.points.map(x=>x.join(",")).join(" "),...style});
   return g;
 }
 function paper(p){
   const svg=create(null,"svg",{width:p.w,height:p.h,viewBox:"0 0 "+p.w+" "+p.h});
   create(svg,"rect",{width:p.w,height:p.h,fill:p.color});
   p.layers.forEach((s,i)=>layer(s,svg).setAttribute("data-layer",i));
   return svg;
 }
 function vector(p){
   const svg=paper(p);
   if(typeof NU_FACE==="string"&&p.layers.some(s=>s.type==="text")){
     const sheet=create(svg,"style",{});
     sheet.textContent="@font-face{font-family:NuMono;src:url("+NU_FACE+") format('truetype');}";
   }
   return new XMLSerializer().serializeToString(svg);
 }
 async function bitmap(p){
   const url=URL.createObjectURL(new Blob([vector(p)],{type:"image/svg+xml"}));
   try{
     const pic=new Image();pic.src=url;await pic.decode();
     const canvas=document.createElement("canvas");canvas.width=p.w;canvas.height=p.h;
     canvas.getContext("2d").drawImage(pic,0,0,p.w,p.h);
     const blob=await new Promise(r=>canvas.toBlob(r,"image/png"));if(!blob)throw Error("Unable to create PNG at this size.");
     return new Uint8Array(await blob.arrayBuffer());
   }finally{URL.revokeObjectURL(url)}
 }
 function attach(root,p,settings,history,updated){
   const svg=paper(p);svg.id="paper";root.append(svg);
   const fit=()=>{
     const style=getComputedStyle(root);
     const scale=Math.min((root.clientWidth-2*parseFloat(style.paddingLeft))/p.w,(root.clientHeight-2*parseFloat(style.paddingTop))/p.h);
     if(scale>0){svg.style.width=Math.floor(p.w*scale)+"px";svg.style.height=Math.floor(p.h*scale)+"px"}
   };
   const observer=new ResizeObserver(fit);observer.observe(root);fit();
   let stroke=null,box=null;
   const bound=(x,max)=>Math.round(Math.min(max,Math.max(0,x))*10)/10;
   function point(evt){
     const hit=svg.createSVGPoint();hit.x=evt.clientX;hit.y=evt.clientY;
     const v=hit.matrixTransform(svg.getScreenCTM().inverse());
     return [bound(v.x,p.w),bound(v.y,p.h)];
   }
   const redraw=()=>{
     svg.replaceChildren(...Array.from(paper(p).childNodes));
     if(settings.selected<0||!p.layers[settings.selected]||settings.tool!=="move")return;
     const selected=svg.children[settings.selected+1],b=selected.getBBox(),s=p.layers[settings.selected];
     const rect={x:s.x+b.x-7,y:s.y+b.y-7,width:b.width+14,height:b.height+14,"stroke-width":2,"stroke-dasharray":"7 4",fill:"none","pointer-events":"none"};
     create(svg,"rect",{...rect,stroke:"#000","stroke-width":4});
     create(svg,"rect",{...rect,stroke:"#fff"});
   };
   redraw();
   svg.style.cursor=settings.tool==="move"?"grab":"crosshair";
   svg.onpointerdown=e=>{
     if(e.button!==0||stroke)return;
     const [x,y]=point(e),tool=settings.tool;
     if(tool==="move"){
       const g=e.target.closest("[data-layer]");
       settings.selected=g?+g.getAttribute("data-layer"):-1;
       if(!g){redraw();updated();return}
     }else{
       if(p.layers.length>=256){updated("The layer limit is 256.");return}
       history();
       const s=shape(tool,settings.paint,{x,y,w:Math.max(p.w*.09,8),h:Math.max(p.h*.12,8),size:tool==="text"?settings.textSize:settings.width,fill:settings.solid});
       if(tool==="pen")s.points=[[0,0],[.1,.1]];
       if(tool==="text")s.text=settings.text||"nu_";
       p.layers.push(s);settings.selected=p.layers.length-1;
     }
     const s=p.layers[settings.selected];
     stroke={id:e.pointerId,x,y,startX:s.x,startY:s.y,s,changed:tool!=="move"};
     svg.setPointerCapture(e.pointerId);redraw();
   };
   svg.onpointermove=e=>{
     if(!stroke||stroke.id!==e.pointerId)return;
     const [x,y]=point(e),dx=x-stroke.x,dy=y-stroke.y,s=stroke.s;
     if(!stroke.changed&&Math.abs(dx)+Math.abs(dy)<2)return;
     if(!stroke.changed){history();stroke.changed=true}
     if(settings.tool==="move"||settings.tool==="text"){
       s.x=Math.round(stroke.startX+dx);s.y=Math.round(stroke.startY+dy);
     }else if(settings.tool==="pen"){
       if(s.points.length>=6000)return;
       const last=s.points[s.points.length-1];
       if(Math.hypot(last[0]-dx,last[1]-dy)<1.6)return;
       s.points.push([Math.round(dx),Math.round(dy)]);
     }else{s.w=Math.round(dx);s.h=Math.round(dy)}
     const old=svg.children[settings.selected+1];
     const g=layer(s,null);g.setAttribute("data-layer",settings.selected);old.replaceWith(g);
     if(settings.tool==="move")for(const r of svg.querySelectorAll("rect[pointer-events]"))r.remove();
   };
   const finish=e=>{
     if(!stroke||e.pointerId!==stroke.id)return;
     stroke=null;redraw();updated();
   };
   svg.onpointerup=svg.onlostpointercapture=svg.onpointercancel=finish;
   return {redraw,disconnect:()=>observer.disconnect()};
 }
 return {sample,shape,validate,attach,vector,bitmap};
})();
