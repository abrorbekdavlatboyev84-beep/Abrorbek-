const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'../source/interface.html'),'utf8'),js=html.split('<script>')[1].split('</script>')[0];
class Elem{
 constructor(tag,id=''){this.tagName=tag;this.id=id;this.children=[];this.className='';this._classes=new Set();this.classList={add:(...x)=>x.forEach(a=>this._classes.add(a)),remove:(...x)=>x.forEach(a=>this._classes.delete(a)),toggle:(c,v)=>{const next=v===undefined?!this._classes.has(c):v;next?this._classes.add(c):this._classes.delete(c);return next},contains:c=>this._classes.has(c)};this.style={setProperty(){}};this.attrs={};this.textContent='';this.value='';this.open=false;this.disabled=false;this.hidden=false;this.dataset={}}
 append(...i){this.children.push(...i)} prepend(...i){this.children.unshift(...i)} replaceChildren(...i){this.children=i}
 addEventListener(){} remove(){} focus(){} click(){if(this.onclick)return this.onclick()} setAttribute(k,v){this.attrs[k]=v}
 showModal(){this.open=true}close(){this.open=false} requestSubmit(){return this.onsubmit?.({preventDefault(){}})}
 querySelectorAll(sel){return this.children.flatMap(x=>[(sel.startsWith('.')?(x.className||'').split(' ').includes(sel.slice(1)):x.tagName===sel)?x:null,...(x.querySelectorAll?.(sel)||[])].filter(Boolean))}
 querySelector(sel){return this.querySelectorAll(sel)[0]||null}
}
const ids={};for(const m of html.matchAll(/<([a-z]+)[^>]*\bid="([A-Za-z0-9]+)"/g))ids[m[2]]=new Elem(m[1],m[2]);
const state={chats:[{id:'test',title:'Yangi suhbat',messages:[]}],active:'test',documents:[{id:'doc',name:'Fizika.pdf',characters:100,date:'2026-12-24'}],tasks:[],memories:[],model:'qwen3:1.7b',prefs:{style:'talk',profile:'flow',voice:'uz-UZ-MadinaNeural',memory:true}};
const calls=[];
const result=j=>({ok:true,json:async()=>j});
let ctx={console,document:{getElementById:id=>{assert(ids[id],id);return ids[id]},createElement:t=>new Elem(t),createTextNode:t=>{const n=new Elem('#text');n.textContent=t;return n},querySelectorAll:()=>[],addEventListener(){},body:new Elem('body'),hidden:false},window:{addEventListener(){}},navigator:{clipboard:{writeText:async()=>{}}},confirm:()=>true,prompt:()=>'',crypto:{randomUUID:()=>'mock-job-1234'},requestAnimationFrame:f=>f(),setInterval:()=>0,setTimeout:()=>0,clearTimeout(){},clearInterval(){},AbortController,TextDecoder,Blob,URL,Date,fetch:async(path,opt)=>{
 calls.push([path,opt?.body]);const b=opt?.body?JSON.parse(opt.body):{};
 if(path==='/api/state'){if(b.action==='prefs')Object.assign(state.prefs,b);return result(state)}
 if(path==='/api/status')return result({connected:true,models:['qwen3:1.7b']});
 if(path==='/api/metrics')return result({cpu:4,ram_total:8*1024**3,ram_used:7*1024**3,disk_free:10*1024**3,disk_total:100*1024**3,disk_used:90*1024**3});
 if(path==='/api/doc-search')return result({hits:[{name:'Fizika.pdf',chunk:1,text:'Om qonuni U=IR'}]});
 if(path==='/api/diagnostics')return result({version:'7.0',platform:'Windows',python:'3.12',frozen:false,ollama:{connected:true,models:['qwen3:1.7b']},voice_available:true,pdf_available:false,metrics:{ram_total:8*1024**3,ram_used:7*1024**3,disk_free:10*1024**3},data_file:'state_v7.json',documents:1});
 throw Error('Unexpected fetch: '+path);
}};
vm.createContext(ctx);vm.runInContext(js,ctx);
(async()=>{await new Promise(r=>setImmediate(r));await new Promise(r=>setImmediate(r));assert.equal(ids.topStatus.textContent,'Tayyor');assert.equal(ids.docCount.textContent,1);assert.equal(ids.ramWarning.hidden,false);
 vm.runInContext('libraryDialog()',ctx);assert(ids.dialog.open);assert.equal(ids.dialogTitle.textContent,'Bilim kutubxonasi');
 vm.runInContext('setLibrary(true)',ctx);assert.equal(vm.runInContext('library',ctx),true);vm.runInContext('setCloud(true)',ctx);assert.equal(vm.runInContext('library',ctx),false);assert.equal(vm.runInContext('cloud',ctx),true);vm.runInContext('setCloud(false)',ctx);
 vm.runInContext('commandsDialog()',ctx);assert.equal(ids.dialogTitle.textContent,'Aqlli buyruqlar');const promptBtn=ids.dialogBody.querySelectorAll('button')[0];promptBtn.click();assert(ids.question.value.startsWith('Hisobla'));assert.equal(ids.send.disabled,false);
 await vm.runInContext('diagnosticsDialog()',ctx);assert.equal(ids.dialogTitle.textContent,'Tizim diagnostikasi');assert(ids.dialogBody.querySelectorAll('b').some(x=>x.textContent==='7.0'));
 vm.runInContext("renderMarkdown(document.getElementById('conversation'),'## Sarlavha\\n**Python**\\n<img src=x onerror=alert(1)>')",ctx);assert(ids.conversation.querySelectorAll('strong').some(x=>x.textContent==='Python'));assert.equal(ids.conversation.querySelectorAll('img').length,0);
 const evalUI=code=>vm.runInContext(code,ctx);
 for(const [phrase,key,rest] of [['Salom, JARVIS','jarvis',''],['FRIDAY, tizimni tekshir','friday','tizimni tekshir'],['Salom, EDITH','edith',''],['EDITH, Kameradagi obyektni aniqlab ber','edith','Kameradagi obyektni aniqlab ber']]){
  const parsed=evalUI('parseInvocation('+JSON.stringify(phrase)+')');assert.equal(parsed.assistant,key);assert.equal(parsed.rest,rest);
 }
 assert(evalUI("imageCommand('Kameradagi obyektni aniqlab ber')"));
 assert(evalUI("systemCommand('tizimni tekshir')"));
 assert.equal(evalUI("parseInvocation('Bugun yaxshi kun')"),null);
 evalUI("voiceMode='wake'; speak=(text,key)=>{globalThis.spoken={text,key}}; document.hidden=false; busy=false");
 evalUI("acceptTranscript('Salom, JARVIS',false)");
 assert.equal(ctx.spoken.key,'jarvis');assert(evalUI('wakeReady'));
 evalUI("acceptTranscript('Salom, EDITH',false)");assert.equal(ctx.spoken.key,'edith');
 let submitted='';ids.form.requestSubmit=()=>{submitted=ids.question.value};
 evalUI("acceptTranscript('FRIDAY, tizimni tekshir',false)");
 assert.equal(evalUI('activeAssistant'),'friday');assert.equal(submitted,'tizimni tekshir');
 submitted='';evalUI("acceptTranscript('random conversation',false)");assert.equal(submitted,'');
 assert.equal(ids.styleSelect.value,'talk');
 const v=evalUI("voiceSegments('Bir gap. '+('Bu juda yaxshi tushunarli gap. '.repeat(90)))");
 assert(v.length>1);assert(v[0].length<=220);assert(v.slice(1).every(x=>x.length<=600));
 assert.equal(v.join(' ').replace(/\s+/g,' ').trim(),('Bir gap. '+('Bu juda yaxshi tushunarli gap. '.repeat(90))).replace(/\s+/g,' ').trim());
 const c=state.chats[0];for(let i=0;i<90;i++)c.messages.push({role:i%2?'assistant':'user',content:'Xabar '+i,assistant:'jarvis'});
 evalUI('render()');assert.equal(ids.conversation.children.length,41);
 assert(ids.conversation.children[0].textContent.includes('Avvalgi'));ids.conversation.children[0].click();assert.equal(ids.conversation.children.length,81);
 console.log('FLOW UI: voice segmentation, talk mode and lazy history PASS');
 console.log('Wake phrase mock tests: PASS (JARVIS, FRIDAY, EDITH, named command, ignore unrelated speech)');
 console.log('MOCK DOM PASS: initialization/status, library, cloud separation, command UI, diagnostics and Markdown')
})().catch(e=>{console.error(e);process.exit(1)})
