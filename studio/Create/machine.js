/* nu_ OS  /  Portable VM for the creator and offline HTML exports.
   Reference semantics for finite binary64 and safe integers. No eval or host calls. */
function nuMachine(tokens) {
  "use strict";
  const require=(ok,why)=>{if(!ok) throw Error(why)};
  const scalar=x=>typeof x==="string"? !x.includes("\0")&&new TextEncoder().encode(x).length<=4096 :
                   Number.isFinite(x)&&(!Number.isInteger(x)||Number.isSafeInteger(x));
  const arg=new Set([1,2,3,12,13,14,16]);
  function parse(source,inputs={}){
    require(typeof source==="string"&&source.length<=262144,"Choose a nu_ program up to 256 KiB.");
    require(!/^# @(unit|asset)\b/.test(source),"Use desktop Studio to build an engine unit or resource.");
    const slots=new Map(), reserved=new Set(),labels=new Map(),used=new Set(),result=[];
    let next=null;
    for(const [index,s] of source.split(/\r\n?|\n/).entries()){
      const line=index+1,word=s.trim(),check=(ok,msg)=>require(ok,"Line "+line+" · "+msg);
      if(word.startsWith("# @slot ")){
        const m=/^# @slot ([a-z_]\w{0,62}) (\d{1,4})$/i.exec(word);
        check(m&&+m[2]<4096&&!reserved.has(+m[2])&&!slots.has(m[1]),"Choose a unique slot from 0 to 4095.");
        slots.set(m[1],+m[2]);reserved.add(+m[2]);continue;
      }
      if(word.startsWith("# @input ")){
        const m=/^# @input ([a-z_]\w{0,62})$/i.exec(word);
        check(m&&next===null&&!used.has(m[1]),"Check this input name.");next=m[1];used.add(next);continue;
      }
      if(!word||word.startsWith("#"))continue;
      if(/^[a-z_]\w*:$/i.test(word)){
        const label=word.slice(0,-1);
        check(!labels.has(label)&&next===null,"Label repeated or input incomplete.");
        labels.set(label,result.length);continue;
      }
      let [,name,t]=/^(\S+)(?:\s+([\s\S]*))?$/.exec(word);
      const op=Object.hasOwn(tokens,name)?tokens[name]:null;
      check(Number.isInteger(op)&&arg.has(op)===(t!==undefined),"Check the instruction and its argument.");
      check(next===null||op===1,"An input needs push and its default value.");
      if(op===1){
        try{t=JSON.parse(t)}catch(_){check(false,'Expected a number or a double-quoted string.')}
        if(next!==null&&Object.hasOwn(inputs,next)){
          const value=inputs[next];check(typeof t===typeof value,"Check the input type.");t=value;
        }
        check(scalar(t),"Expected text up to 4096 bytes, a safe integer or a finite decimal.");
        next=null;
      }else if(op===2||op===3||op===16){
        t=op!==16&&t.startsWith("@")?slots.get(t.slice(1)):/^\d+$/.test(t)?Number(t):undefined;
        check(Number.isInteger(t)&&t<=(op===16?4096:4095),"Invalid slot or length.");
      }
      result.push([op,t,line]);
    }
    require(result.length&&result.length<=65536&&next===null,"Incomplete program or too many instructions.");
    for(const row of result)if([12,13,14].includes(row[0])){
      const jump=labels.get(row[1]);require(jump<result.length,"Line "+row[2]+" · Unknown label.");row[1]=jump;
    }
    for(const name of Object.keys(inputs))require(used.has(name),"Unknown input "+name);
    return result;
  }
  function execute(program,fields=[],maxSteps=80000){
    let stack=[],memory=new Map(fields.map((v,i)=>[i,v])),frames=[],out=[],pc=0,allocated=0,work=0,printed=0;
    require(fields.length<=512&&fields.every(scalar),"Invalid input.");
    const number=x=>{require(typeof x==="number"&&scalar(x),"Expected a finite number in range.");return x};
    const pop=()=>{require(stack.length,"Nothing to take from the stack.");return stack.pop()};
    const take=n=>{require(n<=stack.length,"More inputs needed.");return stack.splice(stack.length-n,n)};
    const vector=(v,n)=>{require(Array.isArray(v)&&v.length>0&&v.length<=256&&(!n||v.length===n),"Check the vector length.");return v.map(number)};
    const matrix=a=>{require(Array.isArray(a)&&a.length>0&&a.length<=64&&Array.isArray(a[0])&&a[0].length<=64,"Check the matrix dimensions.");return a.map(r=>vector(r,a[0].length))};
    const transpose=a=>a[0].map((_,i)=>a.map(r=>r[i]));
    const sum=a=>a.reduce((x,y)=>x+y,0);
    const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
    const index=(a,i)=>{require((Array.isArray(a)||typeof a==="string")&&Number.isInteger(i)&&i>=-a.length&&i<a.length,"Index out of range.");return i<0?a.length+i:i};
    const charge=n=>{work+=n;require(work<=3000000,"Operation limit reached.")};
    const push=v=>{
      if(Array.isArray(v)){allocated+=v.length+1;charge(v.length);require(allocated<=262144,"Array memory limit.")}
      else require(scalar(v),"Value exceeds the portable number or text limit.");
      stack.push(v);require(stack.length<=4096,"Stack limit reached.");
    };
    function step(o,a){
      if(o===1)push(a);
      else if(o===2){require(memory.has(a),"Read from an unset slot.");push(memory.get(a))}
      else if(o===3)memory.set(a,pop());
      else if((o>=4&&o<=10)||(o>=20&&o<=24)){
        const y=pop(),x=pop();
        if(o===4&&typeof x==="string"&&typeof y==="string"){push(x+y);return}
        number(x);number(y);
        if([7,8,24].includes(o))require(y!==0,"Cannot divide by zero.");
        push(o===4?x+y:o===5?x-y:o===6?x*y:o===7?Math.floor(x/y):o===8?x-Math.floor(x/y)*y:
             o===9?+(x<y):o===10?+(x===y):o===20?+(x<=y):o===21?+(x>y):o===22?+(x>=y):o===23?+(x!==y):x/y);
      }else if(o===11){
        const x=pop();require(scalar(x),"Print a number or text.");
        printed+=new TextEncoder().encode(String(x)).length;
        require(out.length<4096&&printed<=65536,"Output is too long.");out.push(x);
      }else if(o===12)pc=a;
      else if(o===13){const v=pop();if(Array.isArray(v)?!v.length:!v)pc=a}
      else if(o===14){require(frames.length<32,"Call depth limit.");frames.push([pc,memory]);pc=a;memory=new Map()}
      else if(o===15){require(frames.length,"Return outside a call.");[pc,memory]=frames.pop()}
      else if(o===16)push(take(a));
      else if(o===17){const i=pop();let v=pop();if(typeof v==="string")v=Array.from(v);push(v[index(v,i)])}
      else if(o===18){const v=pop();require(typeof v==="string"||Array.isArray(v),"Expected text or an array.");push(typeof v==="string"?Array.from(v).length:v.length)}
      else if(o===19)pop();
      else if(o>=25&&o<=27)push([Math.sqrt,Math.sin,Math.cos][o-25](number(pop())));
      else if(o===28){const v=pop(),i=pop(),arr=pop();require(Array.isArray(arr)&&scalar(v),"Use an array and a single value.");arr[index(arr,i)]=v}
      else if(o>=281&&o<=285){
        const [p,q]=[[274,256],[256,25],[258,274],[273,274],[269,274]][o-281];step(p);step(q);
      }else if(o===265){const b=pop(),c=pop();require(typeof b==="string"&&typeof c==="string","Expected text.");push(+(b===c))}
      else if([266,269,270,271,272].includes(o)){
        const list=pop();require(Array.isArray(list)&&(list.length||o===266),"Expected a numerical array.");
        charge(list.length);const v=list.map(number),m=sum(v)/v.length;
        push(o===266?sum(v):o===269?m:o===270?Math.min(...v):o===271?Math.max(...v):sum(v.map(x=>(x-m)**2))/v.length);
      }else if(o>=276&&o<=280){
        if(o===276){
          const y=vector(pop(),3),x=vector(pop(),3);
          push(x.map((_,i)=>number(x[(i+1)%3]*y[(i+2)%3]-x[(i+2)%3]*y[(i+1)%3])));
        }else if(o===277){
          const x=vector(pop(),3),d=Math.hypot(...x);require(d>0,"Cannot normalize zero.");push(x.map(t=>number(t/d)));
        }else if(o===278){
          const y=matrix(pop()),x=matrix(pop());require(x[0].length===y.length,"Check the matrix dimensions.");
          const cols=transpose(y);charge(cols.length*y.length*x.length);
          push(x.map(r=>cols.map(c=>number(dot(r,c)))));
        }else if(o===279)push(transpose(matrix(pop())));
        else{
          const x=vector(pop()),m=Math.max(...x),v=x.map(t=>Math.exp(t-m)),s=sum(v);
          push(v.map(t=>number(t/s)));
        }
      }else{
        const count={256:1,257:2,258:3,259:2,260:1,261:2,262:2,263:3,264:4,267:4,268:6,273:6,274:1,275:1}[o];
        require(count,"Unsupported command.");
        const [x,y,z,b,c,d]=take(count).map(number);
        if(o===263)require(y<=z,"Reversed clamp bounds.");
        push(o===256?x*x:o===257?Math.hypot(x,y):o===258?x+(y+z):o===259?x/2+y/2:
          o===260?Math.abs(x):o===261?Math.min(x,y):o===262?Math.max(x,y):o===263?Math.max(y,Math.min(x,z)):
          o===264?Math.hypot(x-z,y-b):o===267?x*z+y*b:o===268?Math.hypot(x-b,y-c,z-d):
          o===273?x*b+y*c+z*d:o===274?Math.max(0,x):1/(1+Math.exp(-x)));
      }
    }
    for(let i=0;i<maxSteps;i++){
      require(program[pc],"End the program with halt.");
      const [o,a,line]=program[pc++];
      if(o===0){require(!frames.length,"Return before halt.");return out}
      try{step(o,a)}catch(e){throw Error("Line "+line+" · "+e.message)}
    }
    throw Error("Instruction limit reached.");
  }
  return {parse,execute,run:(s,f=[],args={},n=80000)=>execute(parse(s,args),f,n)};
}
