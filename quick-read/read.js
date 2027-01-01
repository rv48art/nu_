// SPDX-License-Identifier: GPL-3.0-or-later
// Quick Read. Web APIs handle bytes and presentation. The fixed, bundled nu_ programs handle input events.
const $=id=>document.getElementById(id);
const {wrap,unwrap,bytes,title,limit,magic,same,digest}=NuPack;
const defined=(o,k)=>Object.hasOwn(o,k);
const machine=nuMachine(PACK.tokens);
const parsed=new Map(["Read","Count","Header"].map(name=>[name,machine.parse(PACK.programs[name])]));
const number=x=>x.toLocaleString("en-US");
const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,"0")).join("");
const b64=data=>Uint8Array.from(atob(data),c=>c.charCodeAt(0));
let current=null,serial=0,objectURL="",tab="show";
const statuses=text=>{$("status").textContent=text};
function textNode(tag,text){
 const n=document.createElement(tag);n.textContent=text;return n;
}
function disposition(kind){
 const [result]=machine.run(PACK.programs.Export,[],{kind,verified:1,target:0,supported:1});
 if(![1,3].includes(result))throw Error("The shared nu_ export policy declined this file.");
 return result;
}
function envelope(program,doc){
 const state=new Map(),output=[];
 const event=(type,index,width=0,line="",data=[])=>{
  const result=machine.execute(parsed.get(program),[type,index,doc.kind,doc.ext,doc.data.length,doc.sha,doc.original,width,line,...data],10000,state);
  output.push(...result);
 };
 event(0,0);
 let count=0;
 if(program==="Header"&&doc.data.length){
  const block=new Uint8Array(128);block.set(doc.data.subarray(0,128));
  // Header.nu uses only the first record. The original size is part of every event.
  event(1,1,Math.min(doc.data.length,128),"",block);
  count=Math.ceil(doc.data.length/128);
 }
 if(program==="Count"){
  if(doc.data.length>4194304)throw Error("Count.nu reads up to 4 MiB of UTF-8 text.");
  const text=new TextDecoder("utf-8",{fatal:true}).decode(doc.data);
  if(text.includes("\0"))throw Error("Choose UTF-8 text without NUL bytes for Count.nu.");
  const lineEvent=line=>{
   const n=bytes(line).length;
   if(++count>8192||n>4096)throw Error("Use up to 8,192 lines, each no longer than 4,096 bytes.");
   event(1,count,n,line);
  };
  let start=0;
  for(let i=0;i<text.length;i++){
   const ch=text.charCodeAt(i);
   if(ch===10||ch===13){
    lineEvent(text.slice(start,i));
    if(ch===13&&text.charCodeAt(i+1)===10)i++;
    start=i+1;
   }
  }
  if(start<text.length)lineEvent(text.slice(start));
 }
 event(2,count);
 return output;
}
function formatBytes(raw){
 const lines=[];
 for(let i=0;i<Math.min(4096,raw.length);i+=16){
  const part=raw.slice(i,i+16);
  const grid=Array.from(part,x=>x.toString(16).toUpperCase().padStart(2,"0")).join(" ").padEnd(47," ");
  lines.push(i.toString(16).padStart(6,"0")+"  "+grid+"  "+Array.from(part,n=>n<32||n>126?".":String.fromCharCode(n)).join(""));
 }
 if(raw.length>4096)lines.push("Showing the first 4,096 bytes.");
 return lines.join("\n")||"Empty file";
}
function stopMedia(){
 const target=$("preview");
 const old=target.querySelector("audio,video");
 if(old){old.pause();old.removeAttribute("src");old.load()}
 target.replaceChildren();
 if(objectURL)URL.revokeObjectURL(objectURL);
 objectURL="";
}
const media={
 png:"image/png",jpg:"image/jpeg",jpeg:"image/jpeg",gif:"image/gif",webp:"image/webp",bmp:"image/bmp",avif:"image/avif",
 mp3:"audio/mpeg",wav:"audio/wav",wave:"audio/wav",flac:"audio/flac",ogg:"audio/ogg",oga:"audio/ogg",opus:"audio/ogg",m4a:"audio/mp4",
 mp4:"video/mp4",m4v:"video/mp4",webm:"video/webm",ogv:"video/ogg",mov:"video/quicktime"
};
function showPreview(){
 const panel=$("preview"),doc=current,raw=doc.data;
 panel.className="";
 if(tab==="hex"){panel.className="bytes";panel.textContent=formatBytes(raw);return}
 if(!raw.length){panel.textContent="Empty file";return}
 if(defined(media,doc.ext)){
  const mime=media[doc.ext],kind=mime.split("/")[0],btn=textNode("button","Load "+kind+" preview");
  panel.className="center";panel.append(btn);
  btn.onclick=()=>{
   if(doc!==current||tab!=="show")return;
   const player=document.createElement(kind==="image"?"img":kind);
   if(kind==="image"){player.alt=doc.original;player.decoding="async"}
   else{player.controls=true;player.preload="metadata";player.autoplay=false;player.muted=true}
   player.onerror=()=>{
    if(player.parentNode===panel)panel.textContent="This browser could not preview this file. You can still inspect its bytes.";
   };
   objectURL=URL.createObjectURL(new Blob([raw],{type:mime}));player.src=objectURL;
   panel.replaceChildren(player);
  };
  return;
 }
 try{
  const n=Math.min(131072,raw.length);
  const value=new TextDecoder("utf-8",{fatal:true}).decode(raw.subarray(0,n),{stream:n<raw.length});
  if(/[\x00-\x08\x0b\x0c\x0e-\x1f]/.test(value))throw Error();
  panel.textContent=value+(n<raw.length?"\n\nShowing the first 128 KiB.":"");
 }catch{
  panel.className="bytes";panel.textContent="Binary preview\n\n"+formatBytes(raw);
 }
}
function runProgram(){
 if(!current)return;
 const name=$("program").value;
 $("code").textContent=PACK.programs[name];
 try{
  const out=envelope(name,current);
  let rows;
  if(name==="Header")rows=[out[0],"","Only the file prefix was inspected."];
  else if(name==="Count"){
   rows=[];for(let i=0;i<out.length;i+=2)rows.push(out[i].padEnd(9)+out[i+1]);
  }else rows=[out[0],"Type     ."+out[1],"Bytes    "+number(out[2]),"SHA-256",out[3]];
  $("result").textContent=rows.join("\n");
 }catch(e){$("result").textContent=e instanceof TypeError?"Choose UTF-8 text for this reader.":e.message}
}
function selectTab(id){
 if(!current)return;
 stopMedia();tab=id;
 for(const name of ["show","hex","run"])$(name).setAttribute("aria-pressed",String(name===tab));
 $("preview").hidden=tab==="run";
 $("results").hidden=tab!=="run";
 if(tab==="run")runProgram();else showPreview();
}
function reset(){
 ++serial;current=null;stopMedia();statuses("");
 $("file").value="";$("landing").hidden=false;$("loaded").hidden=true;
 for(const id of ["name","details","prefix","result","code","digest","save","advice","badge"])$(id).replaceChildren();
 for(const details of document.querySelectorAll("#loaded details"))details.open=false;
 $("save").disabled=false;$("program").value="Read";$("drop").removeAttribute("aria-busy");
}
function display(doc){
 const badge=doc.wrapped?"."+doc.suffix:"."+doc.ext;
 const summary=[["Original","."+doc.ext],["Size",number(doc.data.length)+" B"],["nu_ type","."+doc.suffix],["Source",doc.wrapped?"Verified copy":"Ordinary file"]];
 $("badge").textContent=badge;
 $("name").textContent=doc.original;
 for(const [k,v] of summary)$("details").append(textNode("dt",k),textNode("dd",v));
 $("prefix").textContent="Header.nu  /  "+envelope("Header",doc)[0];
 $("digest").textContent=doc.sha;
 $("advice").textContent=doc.unknown?"Unknown extension. The data restores as a .bin file.":doc.wrapped?
    "Both checksums match. "+(doc.kind===4?"Only export programs you trust.":"Your browser will save a separate file."):
    "The copy preserves the original bytes.";
 $("save").textContent=doc.wrapped?"Export original  ."+doc.ext:"Save  ."+doc.suffix+"  copy";
 $("landing").hidden=true;$("loaded").hidden=false;
 selectTab("show");
}
async function openFile(file){
 reset();
 const id=serial;
 $("drop").setAttribute("aria-busy","true");statuses("Reading locally…");
 try{
  if(!globalThis.crypto?.subtle)throw Error("Open this page locally in a browser with SHA-256 support or use nu_ Files.");
  if(!Number.isSafeInteger(file.size)||file.size<0||file.size>limit+1024)throw Error("Use nu_ Files for files over 8 MiB.");
  const name=file.name.replace(/\\/g,"/").split("/").pop();
  const dot=name.lastIndexOf("."),last=dot<0?"":name.slice(dot+1).toLowerCase();
  const raw=new Uint8Array(await file.arrayBuffer());
  if(file.size!==raw.length)throw Error("This file changed. Open it again.");
  const labelled=defined(PACK.family,last);
  const wrapped=labelled||same(raw.subarray(0,8),magic);
  let data,base,ext,unknown=false;
  if(wrapped){
   if(!labelled&&last&&last!=="bin")throw Error("The file header and extension disagree.");
   const decoded=await unwrap(raw,labelled?last:PACK.suffix[raw[8]]);
   ({data,name:base,ext}=decoded);
  }else{
   if(raw.length>limit)throw Error("Use nu_ Files for files over 8 MiB.");
   unknown=!defined(PACK.types,last);
   base=title(dot<0?name:name.slice(0,dot));ext=unknown?"bin":last;data=raw;
  }
  const sha=hex(await digest(data));
  if(serial!==id)return;
  const kind=PACK.types[ext];
  current={data,base,ext,kind,wrapped,sha,unknown,original:base+"."+ext,suffix:PACK.suffix[kind]};
  display(current);
  statuses("");
 }catch(e){
  if(serial===id){reset();statuses(e instanceof TypeError?"Could not validate this file. Check its encoding and contents.":e.message)}
 }finally{if(serial===id)$("drop").removeAttribute("aria-busy")}
}
async function save(){
 const doc=current;
 if(!doc||$("save").disabled)return;
 $("save").disabled=true;
 try{
  let data,name;
  if(doc.wrapped){
   if(disposition(doc.kind)===3&&!confirm("Export the program "+doc.original+"?\n\nA valid checksum cannot verify its publisher. Only export code you trust."))return;
   data=doc.data;name=doc.original;
  }else{
   data=await wrap(doc.base,doc.ext,doc.data);name=doc.base+"."+doc.suffix;
   const check=await unwrap(data,doc.suffix);
   if(check.name!==doc.base||check.ext!==doc.ext||!same(check.data,doc.data))throw Error("Could not verify the new copy.");
  }
  if(doc!==current)return;
  const a=document.createElement("a");
  a.download=name;a.href=URL.createObjectURL(new Blob([data],{type:"application/octet-stream"}));
  document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),10000);
  statuses("Save requested for "+name+". Check your browser’s downloads.");
 }catch(e){if(doc===current)statuses(e.message)}
 finally{if(doc===current)$("save").disabled=false}
}
function list(){
 const q=$("query").value.trim().toLowerCase().replace(/^\./,"");
 const area=$("list");area.replaceChildren();
 for(const [suffix,kind] of Object.entries(PACK.family)){
  const label=PACK.labels[kind],all=Object.keys(PACK.types).filter(k=>PACK.types[k]===kind);
  const values=q&&!suffix.startsWith(q)&&!label.toLowerCase().startsWith(q)?all.filter(k=>k.startsWith(q)):all;
  if(!values.length)continue;
  const details=document.createElement("details"),summary=textNode("summary","."+suffix);
  summary.append(textNode("span",label+" / "+values.length));
  details.open=q!=="";
  details.append(summary,textNode("p",values.map(x=>"."+x).join("  ")));
  area.append(details);
 }
 if(!area.children.length)area.append(textNode("p","No extension matched. Quick Read can still store unknown files as binary data."));
}
$("query").oninput=list;
$("browse").onclick=()=>$("file").click();
$("file").onchange=()=>{const f=$("file").files[0];if(f)void openFile(f)};
for(const [i,name] of ["sample","copy"].entries())$(name).onclick=()=>openFile(new File([b64(PACK.examples[i])],i?"Colours.nufile":"Colours.txt"));
for(const name of ["show","hex","run"])$(name).onclick=()=>selectTab(name);
$("program").onchange=runProgram;
$("save").onclick=save;$("reset").onclick=()=>{reset();$("browse").focus()};
window.addEventListener("dragover",e=>{e.preventDefault();document.body.classList.add("drag")});
window.addEventListener("dragleave",e=>{if(!e.relatedTarget)document.body.classList.remove("drag")});
window.addEventListener("drop",e=>{
 e.preventDefault();document.body.classList.remove("drag");
 if(e.dataTransfer?.files?.length===1)void openFile(e.dataTransfer.files[0]);
 else{reset();statuses("Drop one local file at a time.")}
});
window.addEventListener("pagehide",reset);
list();
