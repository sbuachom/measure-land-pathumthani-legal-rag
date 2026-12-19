// Regression tests for DPT wait lifecycle. Uses the actual legacy request
// functions with DOM/fetch stubs; no external DPT or legal claims.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const root=path.resolve(__dirname,'..');
const read=f=>fs.readFileSync(path.join(root,f),'utf8');
const core=read('public/landMeasureCore.js');
const start=core.indexOf('        function renderPlanningFailure(message)');
const end=core.indexOf('        // Event listener for when drawing is complete', start);
assert.ok(start>=0&&end>start);
const requestCode=core.slice(start,end);
function mock(fetch,limit=1000){
 const events=[],elements=new Map();
 function element(id){
  if(!elements.has(id)) elements.set(id,{hidden:true,disabled:false,innerHTML:'',textContent:'',classList:{remove(){},add(){}},addEventListener(type,f){this[type]=f}});
  return elements.get(id);
 }
 let progress=true,rendered=null;
 const ctx=vm.createContext({
  activeDptWait:null, DPT_WAIT_LIMIT_MS:limit, legalParcelRevision:0, latestDptJobId:null,
  AbortController,setTimeout,clearTimeout,fetch,console:{warn(){}},
  document:{getElementById:element},window:{dispatchEvent:e=>events.push(e.type)},CustomEvent:class{constructor(type){this.type=type}},
  getCenterCoordinateValues:()=>({lat:14,lng:100.5}),getLegalGeometry:()=>({type:'Polygon',coordinates:[]}),
  resetPlanningResult:()=>{},escapeHtml:s=>String(s).replace(/</g,'&lt;'),
  setPlanningProgress:()=>{progress=true},hidePlanningProgress:()=>{progress=false},
  renderPlanningResult:r=>{rendered=r},showMessage:()=>{}
 });
 vm.runInContext(requestCode,ctx);
 return {ctx,events,element,progress:()=>progress,rendered:()=>rendered};
}
const response=body=>({ok:true,json:async()=>body});
const pending=signal=>new Promise((resolve,reject)=>signal.addEventListener('abort',()=>reject(new Error('aborted')),{once:true}));
test('no 3D controls, dependency, or runtime code',()=>{
 assert.doesNotMatch(read('src/App.jsx'),/btn-3d|three-overlay/);
 assert.doesNotMatch(read('src/main.jsx'),/from ['"]three/);
 assert.equal(require(path.join(root,'package.json')).dependencies.three,undefined);
 assert.doesNotMatch(core,/show3DModel|\bTHREE\b/);
});
test('DPT browser failure hides progress, does not leak stack trace, opens manual flow',async()=>{
 const m=mock(async url=>url==='/open-dpt'?response({success:true,job_id:'error-job'}):response({status:'error',done:true,error:'SessionNotCreatedException: Chrome instance exited. Stacktrace #0'}));
 await m.ctx.openDptCoordinateSearch();
 assert.equal(m.progress(),false);
 assert.equal(m.element('dpt-check-btn').disabled,false);
 assert.match(m.element('planning-result-content').innerHTML,/ยังตรวจสอบสีและหมายเลขผังเมืองไม่ได้/);
 assert.doesNotMatch(m.element('planning-result-content').innerHTML,/Stacktrace/);
 assert.equal(m.ctx.latestDptJobId,null);
 m.element('planning-manual-rag-btn').click();
 assert.ok(m.events.includes('land-measure-legal-manual'));
});
test('complete DPT identity still opens Legal RAG automatically',async()=>{
 const r={success:true,provider:'dpt',found:true,dpt:{zone_color:'สีแดง',zone_code:'3.9',routing:{}}};
 const m=mock(async url=>url==='/open-dpt'?response({success:true,job_id:'ok-job'}):response({status:'done',result:r}));
 await m.ctx.openDptCoordinateSearch();
 assert.equal(m.ctx.latestDptJobId,'ok-job');
 assert.ok(m.events.includes('land-measure-legal-ready'));
 assert.equal(m.rendered().dpt.zone_code,'3.9');
 assert.equal(m.progress(),false);
});
test('timeout also stops a hung initial fetch and shows fallback',async()=>{
 const m=mock(async (_,opts)=>pending(opts.signal),20);
 await m.ctx.openDptCoordinateSearch();
 assert.equal(m.progress(),false);
 assert.match(m.element('planning-result-content').innerHTML,/เกิน 45 วินาที/);
});
test('stop waiting closes progress and enables manual entry',async()=>{
 const m=mock(async (_,opts)=>pending(opts.signal));
 const job=m.ctx.openDptCoordinateSearch();
 m.ctx.stopDptWait();
 await job;
 assert.equal(m.progress(),false);
 assert.match(m.element('planning-result-content').innerHTML,/หยุดรอผล DPT แล้ว/);
 assert.equal(m.element('dpt-check-btn').disabled,false);
});
test('inline GIS lookup returns both DPT values without closing GIS or opening RAG',async()=>{
 const r={success:true,provider:'dpt',found:true,dpt:{zone_color:'สีแดง',zone_code:'3.9',routing:{}}};
 const m=mock(async url=>url==='/open-dpt'?response({success:true,job_id:'inline-job'}):response({status:'done',result:r}));
 const result=await m.ctx.openDptCoordinateSearch({inline:true});
 assert.equal(result.result.dpt.zone_code,'3.9');
 assert.equal(result.result.dpt.zone_color,'สีแดง');
 assert.equal(result.jobId,'inline-job');
 assert.equal(m.ctx.latestDptJobId,'inline-job');
 assert.equal(m.rendered(),null);
 assert.deepEqual(m.events,[]);
});
test('inline incomplete DPT identity keeps missing color and disables RAG job',async()=>{
 const r={success:true,provider:'dpt',found:false,dpt:{zone_color:null,zone_code:'3.9',routing:{}}};
 const m=mock(async url=>url==='/open-dpt'?response({success:true,job_id:'partial'}):response({status:'done',result:r}));
 const result=await m.ctx.openDptCoordinateSearch({inline:true});
 assert.equal(result.result.dpt.zone_color,null);
 assert.equal(result.jobId,null);
 assert.equal(m.ctx.latestDptJobId,null);
});
test('inline stop or close cancels fetch without old result modal',async()=>{
 const m=mock(async (_,opts)=>pending(opts.signal));const ac=new AbortController();
 const job=m.ctx.openDptCoordinateSearch({inline:true,signal:ac.signal});
 ac.abort();
 await assert.rejects(job,/หยุดรอ/);
 assert.equal(m.rendered(),null);
 assert.equal(m.ctx.latestDptJobId,null);
 assert.deepEqual(m.events,[]);
});

test('main map action invokes DPT directly, without a zoning GIS status request',()=>{
 const app=read('src/App.jsx');
 assert.match(app,/const openDpt=\(\)=>\{setLegalOpen\(false\);window\.openDptCoordinateSearch\?\.\(\)\}/);
 assert.match(app,/onClick=\{openDpt\}/);
 assert.doesNotMatch(app,/onClick=\{openGis\}|<GisPanel/);
});
