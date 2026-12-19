/* Optional client-side DPT connector. Uses only the public DPT UI, never
 * hidden APIs, cookies, tokens, proxies or simulated zoning values. */
const DPT='https://landuseplan.dpt.go.th/map/';
const allowedOrigins=new Set(['https://super-duper-waddle-gx446jv64pw4cvp4w-5173.app.github.dev','http://localhost:5173','http://127.0.0.1:5173']);
let busy=false;
function authorized(sender){try{return allowedOrigins.has(new URL(sender.url).origin)&&Number.isInteger(sender.tab?.id)}catch{return false}}
function coordinate(value,min,max){return typeof value==='number'&&Number.isFinite(value)&&value>=min&&value<=max}
function loaded(tabId,deadline){return new Promise((resolve,reject)=>{
 let done=false,timer;
 const finish=(err)=>{if(done)return;done=true;clearTimeout(timer);chrome.tabs.onUpdated.removeListener(update);chrome.tabs.onRemoved.removeListener(removed);err?reject(err):resolve()};
 const update=(id,change)=>{if(id===tabId&&change.status==='complete')finish()};
 const removed=id=>{if(id===tabId)finish(Error('DPT_TAB_CLOSED'))};
 chrome.tabs.onUpdated.addListener(update);chrome.tabs.onRemoved.addListener(removed);
 timer=setTimeout(()=>finish(Error('DPT_PAGE_LOAD_TIMEOUT')),Math.max(1,deadline-Date.now()));
 chrome.tabs.get(tabId).then(t=>{if(t.status==='complete')finish()}).catch(()=>finish(Error('DPT_TAB_UNAVAILABLE')));
})}
/** Executed in DPT's page, only via explicit permission for its public map. */
async function runPublicDptLookup(lat,lng,deadline){
 const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
 const clean=v=>String(v||'').replace(/\u00a0/g,' ').replace(/\s+/g,' ').trim();
 const text=e=>clean(e?.innerText||e?.textContent);
 const visible=e=>!!e&&e.getClientRects().length>0&&getComputedStyle(e).visibility!=='hidden'&&getComputedStyle(e).display!=='none';
 const all=(selector,scope=document)=>Array.from(scope.querySelectorAll(selector)).filter(visible);
 const xpath=path=>document.evaluate(path,document,null,XPathResult.FIRST_ORDERED_NODE_TYPE,null).singleNodeValue;
 const clickable=e=>{if(!visible(e)||e.disabled)return false;const r=e.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2,hit=document.elementFromPoint(x,y);return !!hit&&(hit===e||e.contains(hit))};
 async function waitFor(f,error){while(Date.now()<deadline){const x=f();if(x)return x;await delay(200)}throw Error(error)}
 async function click(f,error){const e=await waitFor(()=>{const el=f();return clickable(el)?el:null},error);e.click();await delay(250);return e}
 const messages=()=>all('.p-message-detail,.p-message-wrapper,.p-toast-message-content,.p-dialog-content,p-messages,lup-message,[role="alert"]').map(text).join(' ');
 const result=()=>{
  const icons=all('img').filter(img=>{try{const u=new URL(img.currentSrc||img.src);return u.protocol==='https:'&&u.hostname==='landuseplan.dpt.go.th'&&u.pathname.startsWith('/files/images/usecode/')&&img.complete&&img.naturalWidth>0}catch{return false}});
  const areas=all('span.text,div.text,p,span,div').map(text).filter(v=>v.length<90).map(v=>v.match(/^(?:บริเวณ\s*(?:หมายเลข)?|หมายเลข\s*บริเวณ)\s*[:：]?\s*([๐-๙0-9]{1,3}(?:\s*\.\s*[๐-๙0-9]{1,3})?(?:\s*\/\s*[๐-๙0-9]{1,3})?)\s*$/)).filter(Boolean).map(m=>m[1].replace(/\s/g,''));
  const codes=[...new Set(areas)]; const area=codes.length===1?codes[0]:'';const icon=icons.length===1?icons[0]:null;
  const plans=[...new Set(all('div.title,h1,h2,h3,h4,span.title,p.title,strong,b,div,span').filter(e=>e.children.length===0||e.matches('div.title,h1,h2,h3,h4,span.title,p.title,strong,b')).map(text).filter(t=>t.includes('ผังเมืองรวม')&&t.length>12&&t.length<220))].sort((a,b)=>b.length-a.length);
  const plan=plans.length&&plans.every(t=>plans[0].includes(t))?plans[0]:'';
  let scope=icon?.parentElement;for(let i=0;scope&&i<7;i++,scope=scope.parentElement){if(scope.querySelector('span.head')&&scope.querySelector('span.text'))break}
  const land=scope?all('span.head',scope).map(text).find(Boolean)||'':all('span.head,div.head,.landuse-name').map(text).find(t=>t.includes('ที่ดินประเภท')||t.includes('สี'))||'';
  let symbol='';if(icon&&icon.naturalWidth>=8&&icon.naturalHeight>=8&&icon.naturalWidth<=512&&icon.naturalHeight<=512){try{const c=document.createElement('canvas');c.width=icon.naturalWidth;c.height=icon.naturalHeight;c.getContext('2d').drawImage(icon,0,0);symbol=c.toDataURL('image/png')}catch{}}
  if(symbol.length>512*1024)symbol='';
  const effective=all('span').map(text).find(t=>t.includes('ประกาศบังคับใช้'))||'';
  const color=icon?clean(icon.getAttribute('alt')||icon.getAttribute('title')):'';
  return {plan_name:plan,landuse_name:land,area_text:area,color,effective_date:effective,symbol_url:icon?(icon.currentSrc||icon.src):'',symbol_data:symbol};
 };
 try{
  if(location.protocol!=='https:'||location.hostname!=='landuseplan.dpt.go.th'||!location.pathname.startsWith('/map/'))throw Error('DPT_ORIGIN_MISMATCH');
  // Never click through an obscuring spinner, alert or verification dialog.
  await click(()=>xpath("//div[contains(@class,'list-box')][.//svg-icon]"),'DPT_SEARCH_MENU_TIMEOUT');
  await click(()=>xpath("//span[normalize-space()='ค่าพิกัด']/ancestor::a[@role='tab']"),'DPT_COORDINATE_MENU_TIMEOUT');
  const radio=await waitFor(()=>{const r=document.querySelector('input#latlong');return r&&visible(r.closest('p-radiobutton')||r.parentElement)?r:null},'DPT_LATLONG_UNAVAILABLE');
  // PrimeNG's radio input may be visually hidden; click its visible label/container.
  if(!radio.checked){const label=document.querySelector('label[for="latlong"]');const host=label||radio.closest('p-radiobutton')||radio.parentElement;await click(()=>host,'DPT_LATLONG_COVERED')}
  await waitFor(()=>radio.checked,'DPT_LATLONG_SELECTION_FAILED');
  const input=async(id,v)=>{const el=await waitFor(()=>{const i=document.querySelector(`p-inputnumber#${id} input`);return clickable(i)?i:null},'DPT_COORDINATE_FIELD_TIMEOUT');const set=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;el.focus();set.call(el,'');el.dispatchEvent(new Event('input',{bubbles:true}));set.call(el,String(v));el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));el.blur();await delay(180);const raw=el.value.replace(/,/g,'');if(!Number.isFinite(Number(raw))||Math.abs(Number(raw)-v)>0.000005)throw Error('DPT_COORDINATE_NOT_ACCEPTED');return el};
  const latInput=await input('latitude',lat),lngInput=await input('longitude',lng);
  if(Math.abs(Number(latInput.value.replace(/,/g,''))-lat)>0.000005||Math.abs(Number(lngInput.value.replace(/,/g,''))-lng)>0.000005)throw Error('DPT_COORDINATE_NOT_ACCEPTED');
  const prior=result();const before=messages();
  await click(()=>xpath("//button[@type='submit'][.//span[normalize-space()='ค้นหา']]"),'DPT_SUBMIT_UNAVAILABLE');
  // Wait for a new visible same-card identity. No old default result reuse.
  await delay(500);
  const final=await waitFor(()=>{const m=messages();if(m!==before&&/ไม่พบข้อมูล|ไม่พบผลการค้นหา|ไม่พบรายการ|ไม่พบพื้นที่|ไม่พบตำแหน่ง|no data found|no results found/i.test(m))return {failure:'DPT_NO_RESULT'};if(m!==before&&/ตรวจสอบข้อมูลสำหรับพื้นที่กรุงเทพมหานคร|ตรวจสอบข้อมูลในพื้นที่กรุงเทพมหานคร/.test(m))return {failure:'DPT_BANGKOK_ALERT'};const r=result();if(!r.area_text||!r.plan_name||(!r.symbol_data&&!r.color&&!/สี/.test(r.landuse_name)))return null;if(prior.area_text&&r.area_text===prior.area_text&&r.plan_name===prior.plan_name&&r.symbol_url===prior.symbol_url)return null;return r},'DPT_RESULT_TIMEOUT');
  if(final.failure)return {ok:false,error:final.failure};
  return {ok:true,page:final};
 }catch(e){return {ok:false,error:String(e.message||'DPT_LOOKUP_FAILED').slice(0,100)}}
}
async function lookup(message,sender){
 if(busy)return {ok:false,error:'DPT_CONNECTOR_BUSY'};
 if(!coordinate(message.lat,-90,90)||!coordinate(message.lng,-180,180))return {ok:false,error:'INVALID_COORDINATE'};
 busy=true;let tab;
 try{
  const deadline=Date.now()+36000;tab=await chrome.tabs.create({url:DPT,active:true});await loaded(tab.id,Math.min(deadline,Date.now()+14000));
  const t=await chrome.tabs.get(tab.id);if(!t.url?.startsWith(DPT))throw Error('DPT_ORIGIN_MISMATCH');
  const results=await chrome.scripting.executeScript({target:{tabId:tab.id},func:runPublicDptLookup,args:[message.lat,message.lng,deadline]});
  const result=results?.[0]?.result;if(!result||typeof result.ok!=='boolean')return {ok:false,error:'DPT_NO_RESPONSE'};
  return result;
 }catch(e){return {ok:false,error:String(e.message||'DPT_CONNECTOR_FAILED').slice(0,100)}}finally{busy=false;try{await chrome.tabs.update(sender.tab.id,{active:true})}catch{}}
}
chrome.runtime.onMessageExternal.addListener((message,sender,respond)=>{
 if(!authorized(sender)||!message||typeof message!=='object')return false;
 if(message.type==='PING_DPT_CONNECTOR'){respond({ok:true,version:'1.0.0'});return false}
 if(message.type!=='DPT_LOOKUP')return false;
 lookup(message,sender).then(respond).catch(()=>respond({ok:false,error:'DPT_CONNECTOR_FAILED'}));return true;
});
