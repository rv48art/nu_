
async function check_all(){
 const results=[];
 function check(ok,label){if(!ok)throw new Error(label); results.push(label);}
 check(nodes.length===84,'catalogue');
 await document.fonts.ready;
 const mono=await document.fonts.load('16px "nu_ Mono"');
 await document.fonts.load('48px NuGeometry');
 await document.fonts.load('48px NuSymbols');
 check(mono.length===1&&mono[0].status==='loaded'&&document.fonts.check('48px NuGeometry')&&document.fonts.check('48px NuSymbols'),'embedded fonts');
 for(let i=0;i<84;i++){
  nodes[i].click();
  check(by('example').textContent===data[i].example.trimEnd(),'name'+i);
  by('toggle').click();
  check(by('example').textContent===data[i].glyphs.trimEnd(),'glyph'+i);
  by('toggle').click();
 }
 const copied=[];Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>{copied.push(text);}}});
 by('copyName').click();by('copyChar').click();by('copy').click();
 check(copied[0]===selected.name&&copied[1]===selected.char&&copied[2]===selected.example,'copy targets');
 by('search').value='nosuch';filter();check(by('matches').textContent==='0 symbols','empty');
 by('search').value='';by('filter').value='alt';filter();check(by('matches').textContent==='25 symbols','geometric filter');
 by('search').value='U+E100';filter();check(by('matches').textContent==='1 symbol','code point');
 by('search').value='';by('filter').value='';filter();by('tone').click();
 check(document.documentElement.classList.contains('light'),'light');
 check(document.documentElement.scrollWidth===document.documentElement.clientWidth,'fits');
 parent.postMessage('PASS '+results.length+' checks','*');
}
check_all().catch(e=>{parent.postMessage('FAILED '+e.message,'*');});
