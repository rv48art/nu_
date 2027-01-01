// SPDX-License-Identifier: GPL-3.0-or-later
// Inputs are bytes. Only the single bundled Compare.nu programme runs.
const $=id=>document.getElementById(id);
const {wrap,unwrap,bytes,limit,magic,same,digest}=NuPack;
const machine=nuMachine(PACK.tokens);
const state=[null,null],listing=[$("a"),$("b")],revisions=[0,0];
const number=x=>x.toLocaleString("en-US");
const hex=raw=>Array.from(raw,v=>v.toString(16).padStart(2,"0")).join("");
const filesafe=name=>name.split(/[\\/]/).pop().replace(/[\u0000-\u001f\u007f-\u009f\u2028-\u202e\u2066-\u2069]/g,"�").slice(0,320)||"Untitled";
const fromB64=s=>Uint8Array.from(atob(s),x=>x.charCodeAt(0));
let result=null,revision=0;
function label(x){return (x.wrapped?"Verified nu_ copy":"Original file")+"  ·  "+number(x.data.length)+" bytes"+(x.wrapped?" inside":"")}
function paint(i){
 const box=listing[i],f=state[i];
 box.setAttribute("aria-busy",String(!!f?.loading));
 box.classList.toggle("bad",!!f?.error);box.classList.toggle("populated",!!f);
 box.querySelector("h2").textContent=f?f.name:"Choose a file";
 box.querySelector(".note").textContent=!f?"Or drop it here":f.error|| (f.loading?"Checking locally…":label(f));
 box.querySelector(".choose").textContent=f?"Change…":"Browse…";
 box.querySelector(".remove").hidden=!f;
 const d=box.querySelector("details");
 d.hidden=!f?.sha;d.open=false;d.querySelector("code").textContent=f?.sha||"";
}
function message(kind,title,detail){
 $("result").dataset.state=kind;
 $("verdict").textContent=title;$("reason").textContent=detail;
}
function compare(){
 ++revision;result=null;$("status").textContent="";$("names").checked=false;
 $("exports").hidden=true;
 if(state.some(f=>f?.error)){
   message("error","Could not compare","Replace or clear the file marked above. No comparison report was created.");return;
 }
 if(state.some(f=>f?.loading)){message("busy","Checking…","Reading and validating local copies.");return}
 const [a,b]=state;
 if(!a||!b){
   const one=!!(a||b);
   message("idle",one?"Choose the "+(a?"second":"first")+" file":"Ready for two files",one?"Try comparing an original and its nu_ copy.":"A valid nu_ copy is unpacked in memory. A program file is treated as data.");
   return;
 }
 let at=0,common=Math.min(a.data.length,b.data.length);
 while(at<common&&a.data[at]===b.data[at])at++;
 const exact=at===common&&a.data.length===b.data.length;
 const [verdict]=machine.run(PACK.program,[],{left:a.sha,right:b.sha,exact:exact?1:0});
 if(!["Same contents","Different contents"].includes(verdict)||(verdict==="Same contents")!==exact){
   message("error","Comparison unavailable","The byte check and comparison program disagree. Try opening the files again.");return;
 }
 let reason;
 if(exact)reason=at?(at===1?"The single byte matches.":"All "+number(at)+" bytes match."):"Both files are empty.";
 else if(at===common)reason="The "+(a.data.length===at?"first":"second")+" file ends after "+number(at)+(at===1?" byte.":" bytes.")+" The other file has "+number(Math.abs(a.data.length-b.data.length))+" extra "+(Math.abs(a.data.length-b.data.length)===1?"byte.":"bytes.");
 else reason="First difference at byte "+number(at+1)+". "+(a.data.length===b.data.length?"Both files are the same size.":"The file sizes also differ.");
 message(exact?"same":"different",verdict,reason);
 result={verdict,reason};
 $("exports").hidden=false;
}
function replace(i,value=null){++revisions[i];state[i]=value;paint(i);compare()}
async function choose(i,file){
 if(!file)return;
 const name=filesafe(file.name);
 replace(i,{name,loading:true});
 const id=revisions[i];
 try{
   if(!globalThis.crypto?.subtle)throw Error("Use a browser with local SHA-256 support.");
   if(!Number.isSafeInteger(file.size)||file.size<0||file.size>limit+1024)throw Error("The limit is 8 MiB per file.");
   const dot=file.name.lastIndexOf("."),last=dot<0?"":file.name.slice(dot+1).toLowerCase();
   const raw=new Uint8Array(await file.arrayBuffer());
   if(raw.length!==file.size)throw Error("File changed. Please select it again.");
   const tagged=Object.hasOwn(PACK.family,last),wrapped=tagged||same(raw.subarray(0,8),magic);
   let data=raw;
   if(wrapped){
      if(!tagged&&last&&last!=="bin")throw Error("The nu_ header and extension disagree.");
      if(!Object.hasOwn(PACK.suffix,raw[8]))throw Error("Invalid nu_ file type.");
      const restored=await unwrap(raw,tagged?last:PACK.suffix[raw[8]]);
      data=restored.data;
   }
   if(data.length>limit)throw Error("The limit is 8 MiB per file.");
   const sha=hex(await digest(data));
   if(id!==revisions[i])return;
   replace(i,{name,data,sha,wrapped});
 }catch(e){
   if(id===revisions[i])replace(i,{name,error:e.message?.includes("limit is")||e.message?.includes("support.")?e.message:"Cannot verify this file. Check its contents and extension."});
 }
}
function download(name,data){
 const url=URL.createObjectURL(new Blob([data],{type:"application/octet-stream"}));
 const a=document.createElement("a");a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove();
 setTimeout(()=>URL.revokeObjectURL(url),20000);
}
async function report(wrapped){
 if(!result)return;
 const current=revision,names=$("names").checked;
 const lines=["nu_ Files / Compare 0.1.0",result.verdict,result.reason];
 for(const [i,f] of state.entries()){
    lines.push("",i?"Second file":"First file");
    if(names)lines.push("Name  "+f.name);
    lines.push(f.wrapped?"Verified nu_ copy":"Original file","Content bytes  "+f.data.length,"Content SHA-256  "+f.sha);
 }
 lines.push("","This compares file contents only. It cannot verify the publisher or file safety.","");
 const text=bytes(lines.join("\n"));
 try{
   if(wrapped){
     const formatted=await wrap("Comparison","txt",text),test=await unwrap(formatted,"nufile");
     if(!same(test.data,text))throw Error("Check report.");
     if(current!==revision||names!==$("names").checked)return;
     download("Comparison.nufile",formatted);
   }else download("Comparison.txt",text);
   $("status").textContent="Report download requested.";
 }catch{
   if(current===revision)$("status").textContent="Could not save this report. Please try again.";
 }
}
for(const [i,box] of listing.entries()){
 const input=box.querySelector("input"),button=box.querySelector(".choose");
 button.onclick=()=>input.click();
 input.onchange=()=>{const f=input.files[0];input.value="";choose(i,f)};
 box.querySelector(".remove").onclick=()=>{replace(i);button.focus()};
 box.ondragover=e=>{e.preventDefault();box.classList.add("drop")};
 box.ondragleave=()=>box.classList.remove("drop");
 box.ondrop=e=>{
   e.preventDefault();box.classList.remove("drop");const files=e.dataTransfer.files;
   if(files.length===1)choose(i,files[0]);
   else if(files.length===2){choose(0,files[0]);choose(1,files[1])}
   else $("status").textContent="Drop one file here, or a pair.";
 };
}
for(const event of ["drop","dragover"])window.addEventListener(event,e=>e.preventDefault());
function demo(edit){
 const original=fromB64(PACK.examples[0]);
 if(edit)original[0]=original[0]===66?98:66;
 choose(0,new File([original],edit?"Edited.txt":"Colours.txt"));
 choose(1,new File([fromB64(PACK.examples[1])],"Colours.nufile"));
}
$("sample").onclick=()=>demo(false);$("edit").onclick=()=>demo(true);
$("clear").onclick=()=>{replace(0);replace(1);listing[0].querySelector(".choose").focus()};
$("report").onclick=()=>report(false);$("wrapped").onclick=()=>report(true);
$("source").textContent=PACK.program;$("saveProgram").onclick=()=>download("Compare.nu",bytes(PACK.program));
compare();
