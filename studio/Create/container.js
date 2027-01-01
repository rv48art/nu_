/* Interoperable writer for the SDK v1 container. Small creator documents only. */
const NuPack=(()=>{
 "use strict";
 const bytes=s=>new TextEncoder().encode(s),read=data=>new TextDecoder("utf-8",{fatal:true}).decode(data);
 const magic=Uint8Array.of(110,117,95,70,13,10,26,1),block=262144,limit=8*1024*1024;
 const guard=(ok,message="This nu_ file is damaged or has the wrong type.")=>{if(!ok)throw Error(message)};
 const same=(a,b)=>a.length===b.length&&a.every((v,i)=>v===b[i]);
 const digest=async data=>new Uint8Array(await crypto.subtle.digest("SHA-256",data));
 function join(list){
  const out=new Uint8Array(list.reduce((sum,b)=>sum+b.length,0));
  let i=0;for(const b of list){out.set(b,i);i+=b.length}return out;
 }
 function title(name){
  const t=Array.from(String(name).normalize("NFC").replace(/[^\p{L}\p{M}\p{N} _()+,\[\]&'-]/gu,"_").trim()).slice(0,40).join("");
  return !t||/^(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])$/i.test(t)?"Project":t;
 }
 async function wrap(name,extension,raw){
  const data=typeof raw==="string"?bytes(raw):raw;
  const kind=PACK.types[extension],ext=bytes(extension),base=bytes(title(name));
  guard(Number.isInteger(kind)&&data instanceof Uint8Array&&data.length<=limit,"Export up to 8 MiB from Create.");
  const header=new Uint8Array(24),view=new DataView(header.buffer);
  header.set(magic);header[8]=kind;header[10]=ext.length;
  view.setUint16(12,base.length);view.setUint16(14,18);view.setUint32(20,data.length);
  const items=[header,ext,base];
  for(let i=0;i<data.length;i+=block){
   const b=data.subarray(i,i+block),frame=new Uint8Array(5);
   new DataView(frame.buffer).setUint32(1,b.length);items.push(frame,b);
  }
  items.push(await digest(data));
  const result=join(items);
  return join([result,await digest(result)]);
 }
 async function inflate(data,expected){
  if(typeof DecompressionStream!=="function")throw Error("Restore this compressed project with nu_ Files, then open its JSON.");
  const reader=new Blob([data]).stream().pipeThrough(new DecompressionStream("deflate")).getReader();
  const out=new Uint8Array(expected);let total=0;
  try{
   while(true){
    const {value,done}=await reader.read();if(done)break;
    guard(value.length<=expected-total);out.set(value,total);total+=value.length;
   }
  }finally{await reader.cancel().catch(()=>{})}
  guard(total===expected);return out;
 }
 async function unwrap(data,suffix){
  guard(data.length>=90&&data.length<=limit+1024&&same(data.subarray(0,8),magic));
  guard(same(data.subarray(-32),await digest(data.subarray(0,-32))));
  const header=new DataView(data.buffer,data.byteOffset,data.byteLength);
  const kind=data[8],n=data[10],t=header.getUint16(12),size=header.getUint32(20);
  guard(!data[9]&&!data[11]&&header.getUint16(14)===18&&header.getUint32(16)===0&&size<=limit&&n>0&&n<=16&&t>0&&t<=200);
  const ext=read(data.subarray(24,24+n)),name=read(data.subarray(24+n,24+n+t));
  guard(PACK.types[ext]===kind&&PACK.suffix[kind]===suffix&&name.length>0&&Array.from(name).length<=96);
  guard(/^[\p{L}\p{M}\p{N} _()+,\[\]&'-]+$/u.test(name)&&name===name.normalize("NFC").trim()&&!/^(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])$/i.test(name));
  const out=new Uint8Array(size);
  let index=24+n+t;
  for(let i=0;i<size;i+=block){
   guard(index+5<=data.length-64);
   const count=Math.min(size-i,block),mode=data[index],len=header.getUint32(index+1);
   index+=5;guard(mode<=1&&len>0&&(mode?len<count:len===count)&&index+len<=data.length-64);
   const b=data.subarray(index,index+len);out.set(mode?await inflate(b,count):b,i);index+=len;
  }
  guard(index+64===data.length&&same(data.subarray(index,index+32),await digest(out)));
  return {ext,name,data:out};
 }
 return {wrap,unwrap,read,bytes,title,limit};
})();
