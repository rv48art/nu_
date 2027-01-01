// SPDX-License-Identifier: GPL-3.0-or-later
// Runs once in a new Worker. The VM only receives scalars, never File or DOM objects.
const encode=s=>new TextEncoder().encode(s);
const check=(ok,message)=>{if(!ok)throw Error(message)};
function decode(data){
 let text;
 try{text=new TextDecoder("utf-8",{fatal:true}).decode(data)}
 catch(_){throw Error("Choose UTF-8 text or use Raw bytes for binary data.")}
 check(!text.includes("\0"),"Text contains NUL. Try Raw bytes.");
 return text;
}
function execute({code,mode,docs}){
 check(encode(code).length<=262144,"Use up to 256 KiB of nu_ source.");
 const limits={info:8388608,bytes:1048576,lines:4194304,pair:4099};
 check(Object.hasOwn(limits,mode),"Choose an input mode.");
 check(docs.length===(mode==="pair"?2:1),"Select the required files first.");
 for(const doc of docs)check(doc.data.length<=limits[mode],
  {lines:"Text lines takes up to 4 MiB.",bytes:"Raw bytes takes up to 1 MiB.",info:"File details takes up to 8 MiB.",pair:"Use two short UTF-8 texts of up to 4,096 bytes each."}[mode]);
 if(mode==="pair"){
  const [left,right]=docs.map(d=>decode(d.data));
  check(encode(left).length<=4096&&encode(right).length<=4096,"Use up to 4,096 UTF-8 bytes per text after the optional BOM.");
  const output=machine.run(code,[],{left,right},100000);
  return {output,records:2};
 }
 const doc=docs[0],instructions=machine.parse(code),memory=new Map(),output=[],budget={steps:12000000};
 const fields=[doc.kind,doc.ext,doc.data.length,doc.sha,doc.original];
 let records=0,volume=0;
 function event(phase,width=0,line="",data=[]){
  check(records<=8192,"Use up to 8,192 records in this reader.");
  let part;
  try{part=machine.execute(instructions,[phase,records,...fields,width,line,...data],100000,memory,budget)}
  catch(e){throw Error((phase===0?"Start":phase===1?"Record "+records:"End")+" · "+e.message)}
  for(const item of part){
   volume+=encode(String(item)).length+1;
   check(volume<=65536&&output.length<4096,"Use up to 4,096 output values and 64 KiB in total.");
   output.push(item);
  }
 }
 event(0);
 if(mode==="lines"){
  const text=decode(doc.data);
  const line=s=>{
   records++;
   const n=encode(s).length;
   check(n<=4096,"Line "+records+" exceeds 4,096 UTF-8 bytes.");
   event(1,n,s);
  };
  let start=0;
  for(let i=0;i<text.length;i++){
   const ch=text.charCodeAt(i);
   if(ch===10||ch===13){
    line(text.slice(start,i));
    if(ch===13&&text.charCodeAt(i+1)===10)i++;
    start=i+1;
   }
  }
  if(start<text.length)line(text.slice(start));
 }else if(mode==="bytes"){
  const chunk=new Uint8Array(128);
  for(let i=0;i<doc.data.length;i+=128){
   const b=doc.data.subarray(i,i+128);chunk.fill(0);chunk.set(b);records++;
   event(1,b.length,"",chunk);
  }
 }
 event(2);
 return {output,records};
}
self.onmessage=e=>{
 try{
  const result=execute(e.data);
  const bytes=result.output.reduce((n,value)=>n+encode(String(value)).length+1,0);
  check(bytes<=65536,"Use up to 64 KiB of printed output.");
  self.postMessage(result);
 }catch(e){self.postMessage({error:String(e.message||"This program could not finish.").slice(0,512)})}
};
