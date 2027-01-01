// SPDX-License-Identifier: GPL-3.0-or-later
// User files are untrusted bytes. Code opened into the editor never runs on load.
const $=id=>document.getElementById(id);
const {wrap,unwrap,bytes,title,limit,magic,same,digest}=NuPack;
const defined=(o,k)=>Object.hasOwn(o,k);
const b64=data=>Uint8Array.from(atob(data),c=>c.charCodeAt(0));
const hex=data=>Array.from(data,x=>x.toString(16).padStart(2,"0")).join("");
const size=n=>n.toLocaleString("en-US")+" B";
const printable=s=>String(s).replace(/[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/g,x=>"\\u"+x.charCodeAt(0).toString(16).padStart(4,"0"));
const code=$("code"),mode=$("mode"),example=$("example");
let base="",original="",active="",sample="",highlight=null,docs=[null,null],running=null,results=null;
let readId=0,sendId=0,revision=0,programLoad=0,busy=false;
const dataInput=[0,1].map(i=>$("input"+i));
function node(type,s){const e=document.createElement(type);e.textContent=s;return e}
function option(parent,value,text){
 const o=node("option",text);o.value=value;parent.append(o);
}
function status(s="",error=false){
 $("status").classList.toggle("error",error);
 $("status").textContent=s;
}
function inform(e){status(e.message||"Unable to read this file.",true)}
function stats(){
 const val=code.value,here=val.slice(0,code.selectionStart),lines=here.split("\n");
 const count=val.split("\n").length;
 $("cursor").textContent="Line "+lines.length+" · Col "+(Array.from(lines[lines.length-1]).length+1);
 $("length").textContent=count.toLocaleString("en-US")+" lines";
 $("changed").hidden=val===original;
 $("resetCode").disabled=val===original;
 if($("numbers").dataset.lines!==String(count)){
  $("numbers").textContent=Array.from({length:count},(_,i)=>i+1).join("\n");
  $("numbers").dataset.lines=count;
 }
 $("numbers").scrollTop=code.scrollTop;
}
function clearResult(msg="Ready to run."){
 results=null;
 $("total").textContent="";
 $("results").replaceChildren(node("p",msg));
 $("saveResult").disabled=true;
 $("details").replaceChildren();
}
function repaint(){
 const pair=mode.value==="pair";
 $("entry1").hidden=!pair;
 $("choose0").setAttribute("aria-label",pair?"Choose first file":"Choose file");
 $("choose1").setAttribute("aria-label","Choose second file");
 for(let i=0;i<2;++i){
  const entry=$("entry"+i),doc=docs[i];
  entry.querySelector(".item").textContent=doc?printable(doc.label):pair?(i?"Second file":"First file"):"Choose a file";
  entry.querySelector(".meta").textContent=doc?size(doc.data.length)+(doc.wrapped?" · verified ."+doc.ext+" inside":" · "+(doc.unknown?"binary":"."+doc.ext)):"or drop a local file here";
 }
 const ready=!!docs[0]&&(!pair||!!docs[1]);
 $("inspect").disabled=!docs.some(Boolean);
 $("clearFiles").disabled=!docs.some(Boolean)&&!busy;
 $("run").disabled=!running&&(busy||!ready||!code.value.trim());
 $("run").classList.toggle("busy",!!running);
 $("runLabel").textContent=running?"■ Stop reader":"▶ Run reader";
 $("saveReader").disabled=!code.value.trim()||!!running||busy;
 $("plain").setAttribute("aria-pressed",String(highlight===0));
 $("wrapped").setAttribute("aria-pressed",String(highlight===1));
}
function stop(){
 const r=running;
 if(!r)return;
 running=null;
 clearTimeout(r.timer);r.work.terminate();URL.revokeObjectURL(r.url);
 repaint();
}
function invalidate(msg){
 stop();revision++;programLoad++;readId++;busy=false;
 clearResult(msg);status();repaint();
}
function inputState(){
 invalidate("Choose an input and run the reader.");
 docs=[null,null];highlight=null;repaint();
}
function install(source,name,key){
 invalidate();
 active=key;base=name;original=source.replace(/\r\n?/g,"\n");
 example.value=key;$("filename").textContent=base+".nu";
 code.value=original;code.setSelectionRange(0,0);code.scrollTop=0;code.scrollLeft=0;
 const known=Object.values(PACK.examples).find(x=>original===x.code.trimEnd()||original===x.code);
 if(known)mode.value=known.mode;
 if(key)mode.value=PACK.examples[key].mode;
 sample=known?.data||"Colours.txt";
 if(key)sample=PACK.examples[key].data;
 $("plain").textContent=PACK.inputs[sample][0].name;
 $("wrapped").textContent=PACK.inputs[sample][1].name;
 inputState();stats();
}
function canReplace(){return code.value===original||confirm("Replace your unsaved edits? Save a copy first to keep them.")}
async function readFile(file){
 if(!file||file.size>limit+1024)throw Error("Choose a local file up to 8 MiB.");
 const label=file.name,dot=label.lastIndexOf("."),last=dot>=0?label.slice(dot+1).toLowerCase():"";
 const raw=new Uint8Array(await file.arrayBuffer());
 const hasMagic=same(raw.subarray(0,8),magic);
 const labelled=defined(PACK.family,last),wrapped=hasMagic||labelled;
 let ext,data,name,unknown=false;
 if(wrapped){
  if(hasMagic&&!labelled&&last&&last!=="bin")throw Error("The file header and extension disagree.");
  try{({ext,data,name}=await unwrap(raw,labelled?last:PACK.suffix[raw[8]]))}
  catch(_){throw Error("Cannot verify this nu_ copy. Check its checksum, type and compression support.")}
 }else{
  if(raw.length>limit)throw Error("Choose a local file up to 8 MiB.");
  unknown=!defined(PACK.types,last);
  name=title(dot>=0?label.slice(0,dot):label);ext=unknown?"bin":last;data=raw;
 }
 return {label,wrapped,unknown,ext,data,name,original:name+"."+ext,kind:PACK.types[ext],sha:hex(await digest(data))};
}
async function loadFiles(tasks,which=null,start=false){
 invalidate("Checking input…");
 const stamp=readId;highlight=null;busy=true;
 for(const [index] of tasks)docs[index]=null;
 repaint();
 try{
  const fresh=await Promise.all(tasks.map(async ([index,file])=>[index,await readFile(file)]));
  if(stamp!==readId)return;
  for(const [i,doc] of fresh)docs[i]=doc;
  highlight=which;busy=false;repaint();
  clearResult("Ready to run.");
  if(start&&active==="Count"&&code.value===original&&docs[0].label==="Colours.txt")launch();
 }catch(e){
  if(stamp===readId){busy=false;clearResult("Input was not read.");repaint();inform(e)}
 }
}
function demo(which,start=false){
 const list=PACK.inputs[sample];
 const tasks=(mode.value==="pair"?[which,1-which]:[which]).map((idx,i)=>{
  const item=list[idx];return [i,new File([b64(item.data)],item.name)];
 });
 return loadFiles(tasks,which,start);
}
function selectExample(k,start=false){
 if(!defined(PACK.examples,k)||!canReplace()){example.value=active;return}
 const p=PACK.examples[k];
 install(p.code,k,k);return demo(0,start);
}
async function openReader(f){
 if(!f)return;
 const stamp=++programLoad;
 try{
  if(!/\.(nu|nuapp)$/i.test(f.name))throw Error("Open .nu source or a .nuapp containing .nu source.");
  if(f.size>263168)throw Error("Choose up to 256 KiB of nu_ source.");
  const d=await readFile(f);
  if(stamp!==programLoad)return;
  if(d.ext!=="nu"||d.data.length>262144)throw Error("Choose up to 256 KiB of .nu source. For .nub bytecode use nu_ Files.");
  let text;
  try{text=new TextDecoder("utf-8",{fatal:true}).decode(d.data)}catch(_){throw Error("Choose UTF-8 nu_ source.")}
  if(!text.trim()||text.includes("\0"))throw Error("Choose a text program without NUL.");
  if(/^\s*# @(unit|asset)\b/.test(text))throw Error("Use desktop Studio for engine units and assets.");
  if(!canReplace())return;
  install(text,d.name,"");status("Reader opened. Review the code and mode, then choose its input.");
  if(innerWidth<=790)$("editor").scrollIntoView({block:"center"});
 }catch(e){if(stamp===programLoad)status((e.message||"Unable to open reader.")+" The current reader is unchanged.",true)}
}
function describe(){
 const panel=$("details");panel.replaceChildren();
 for(const d of docs.filter(Boolean)){
  panel.append(node("h3",printable(d.label)),node("p",d.wrapped?"Container and original checksums matched.":"Local file. No container checksum."));
  const list=node("dl","");
  for(const [key,value] of [["Portable name",d.original],["Original bytes",d.data.length],["SHA-256",d.sha]]){
   list.append(node("dt",key),node("dd",value));
  }
  panel.append(list);
 }
 $("detailBox").showModal();
}
function showOutput({records,output}){
 const panel=$("results");panel.replaceChildren();
 results=output;
 $("total").textContent=mode.value==="pair"?"2 texts":mode.value==="info"?"File details":records.toLocaleString("en-US")+(mode.value==="bytes"?(records===1?" block":" blocks"):(records===1?" line":" lines"));
 const pairs=output.length>0&&output.length%2===0&&output.length<=60&&output.every((v,i)=>i%2===0?typeof v==="string"&&v.length<=35:typeof v==="number");
 if(pairs){
  for(let i=0;i<output.length;i+=2){
   const row=node("div","");row.className="result-row";row.append(node("bdi",printable(output[i])),node("bdi",output[i+1]));panel.append(row);
  }
 }else if(!output.length)panel.append(node("p","The reader finished without printing a value."));
 else panel.append(node("pre",output.map(printable).join("\n")));
 panel.scrollTop=0;$("saveResult").disabled=!output.length;
 status("Finished · "+output.length.toLocaleString("en-US")+(output.length===1?" value":" values"));
}
function launch(){
 if(running){stop();clearResult("Stopped.");status("Stopped. No result was saved.");return}
 if($("run").disabled||document.querySelector("dialog[open]"))return;
 clearResult("Reading…");status("Working locally…");
 let url;
 try{
  url=URL.createObjectURL(new Blob([WORKER],{type:"text/javascript"}));
  const work=new Worker(url);
  const state={work,url};running=state;
  function failed(reason){
   if(running!==state)return;
   stop();clearResult("No result. Check the program and the input mode.");status(reason,true);
  }
  state.timer=setTimeout(()=>failed("Stopped at the 12-second limit."),12000);
  work.onerror=e=>{e.preventDefault();failed("Could not run the local worker. Try an up-to-date browser or the nu_ Files app.")};
  work.onmessage=e=>{
   if(running!==state)return;
   if(e.data.error){failed(e.data.error);return}
   stop();showOutput(e.data);
  };
  work.postMessage({code:code.value,mode:mode.value,docs:docs.slice(0,mode.value==="pair"?2:1)});
  repaint();
 }catch(e){
  if(url)URL.revokeObjectURL(url);
  stop();clearResult("No result.");status("Cannot start the local reader in this browser.",true);
 }
}
$("edit").onclick=()=>{code.focus({preventScroll:true});$("editor").scrollIntoView({block:"center"})};
$("up").onclick=()=>{$("choose0").focus({preventScroll:true});$("entry0").scrollIntoView({block:"center"})};
function propose(){
 $("suggest").textContent=title($("stem").value)+"."+$("format").value;
 $("download").disabled=!$("stem").value.trim();
}
function saveDialog(reader){
 const box=$("saveBox");
 box.dataset.kind=reader?"nu":"txt";
 $("saveTitle").textContent=reader?"Save reader":"Save result";
 $("stem").value=reader?base:base+" result";
 $("format").replaceChildren();
 if(reader){
  option($("format"),"nuapp","nu_ program (.nuapp)");option($("format"),"nu","Editable source (.nu)");
  $("saveNote").textContent="Exports only your reader source, including edits. Set the input mode again when you reopen it.";
 }else{
  option($("format"),"txt","Text (.txt)");option($("format"),"nufile","nu_ file (.nufile)");
  $("saveNote").textContent="Each output value gets one line. Control characters are escaped. Check for private values before sharing.";
 }
 $("saveWarning").textContent="";propose();box.showModal();
}
async function download(){
 const id=++sendId,stamp=revision;
 const ext=$("saveBox").dataset.kind,kind=$("format").value,stem=title($("stem").value);
 const raw=bytes(ext==="nu"?code.value:results.map(printable).join("\n")+"\n");
 const name=stem+"."+kind;
 $("download").disabled=true;
 try{
  if(ext==="nu"&&raw.length>262144)throw Error("Keep the reader under 256 KiB.");
  let data=raw;
  if(kind!==ext){
   data=await wrap(stem,ext,raw);
   const check=await unwrap(data,kind);
   if(check.ext!==ext||check.name!==stem||!same(check.data,raw))throw Error("Could not verify this export.");
  }
  if(revision!==stamp||id!==sendId||!$("saveBox").open)return;
  const a=node("a","");
  const href=URL.createObjectURL(new Blob([data],{type:"application/octet-stream"}));
  a.href=href;a.download=name;document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(href),12000);
  $("saveBox").close();
  status("Download requested for "+name+". Check your downloads.");
 }catch(e){$("saveWarning").textContent=e.message}
 finally{if(id===sendId)$("download").disabled=false}
}
for(const key of ["Count","Table","Media","Header","Read","Bytes","Details","Compare"]){
 option(example,key,key+".nu  ·  "+PACK.examples[key].label);
}
example.options[0].disabled=true;
example.onchange=()=>selectExample(example.value);
$("help").onclick=()=>$("guide").showModal();
$("inspect").onclick=describe;
for(const btn of document.querySelectorAll("[data-close]"))btn.onclick=()=>btn.closest("dialog").close();
$("saveBox").onclose=()=>{sendId++;$("stem").value="";$("suggest").textContent=""};
$("detailBox").onclose=()=>$("details").replaceChildren();
$("saveReader").onclick=()=>saveDialog(true);
$("saveResult").onclick=()=>saveDialog(false);
$("stem").oninput=$("format").onchange=propose;
$("download").onclick=download;
$("plain").onclick=()=>demo(0);
$("wrapped").onclick=()=>demo(1);
$("clearFiles").onclick=inputState;
$("openReader").onclick=()=>$("reader").click();
$("reader").onchange=()=>{const f=$("reader").files[0];$("reader").value="";void openReader(f)};
$("resetCode").onclick=()=>{
 if(!canReplace())return;
 code.value=original;code.setSelectionRange(0,0);code.scrollTop=0;code.scrollLeft=0;
 invalidate();stats();code.focus();
};
code.oninput=()=>{invalidate();stats()};
code.onkeyup=code.onclick=code.onselect=stats;
code.onscroll=()=>{$("numbers").scrollTop=code.scrollTop};
mode.onchange=()=>{
 invalidate();highlight=null;
 if(mode.value!=="pair")docs[1]=null;
 repaint();
};
for(const i of [0,1]){
 const entry=$("entry"+i),input=dataInput[i];
 $("choose"+i).onclick=()=>input.click();
 input.onchange=()=>{const f=input.files[0];input.value="";if(f)void loadFiles([[i,f]])};
 entry.ondragover=e=>{if(e.dataTransfer?.types.includes("Files"))entry.classList.add("on")};
 entry.ondragleave=e=>{if(!entry.contains(e.relatedTarget))entry.classList.remove("on")};
 entry.ondrop=e=>{
  e.preventDefault();entry.classList.remove("on");
  if(document.querySelector("dialog[open]"))return;
  if(e.dataTransfer?.files.length===1)void loadFiles([[i,e.dataTransfer.files[0]]]);
  else {inputState();status("Drop one file per input.",true)}
 };
}
for(const action of ["dragover","drop"])window.addEventListener(action,e=>e.preventDefault());
document.addEventListener("keydown",e=>{
 if(e.key==="Enter"&&(e.ctrlKey||e.metaKey)&&!e.repeat){e.preventDefault();launch()}
});
$("run").onclick=launch;
window.onpagehide=()=>{
 inputState();original="";code.value="";base="";$("filename").textContent="";$("details").replaceChildren();
 for(const d of document.querySelectorAll("dialog[open]"))d.close();
};
window.onpageshow=e=>{if(e.persisted&&globalThis.crypto?.subtle&&window.Worker)selectExample("Count",true)};
if(!globalThis.crypto?.subtle||!window.Worker){
 for(const c of document.querySelectorAll("main button,main select,main input,main textarea"))c.disabled=true;
 status("Local verification and workers are required. Open this page as a file in a current desktop browser.",true);
}else selectExample("Count",true);
