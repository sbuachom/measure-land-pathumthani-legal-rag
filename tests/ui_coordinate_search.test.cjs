const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const core=fs.readFileSync(require('node:path').join(__dirname,'../public/landMeasureCore.js'),'utf8');
const code=core.slice(core.indexOf('        // Coordinate searches are WGS84'),core.indexOf('        // Add Enter key listener'));
function setup(query,fetchFn=()=>{throw Error('coordinate query must not geocode')}) {
 let fetchCalls=0, target, marker, msg, popupOpts;
 const input={value:query};
 const ctx=vm.createContext({
  document:{getElementById:()=>input},searchLocationMarker:null,
  map:{setView:(xy,z)=>{target=[...xy,z]},removeLayer(){}},
  L:{marker:(xy)=>{marker=[...xy];const o={addTo:()=>o,bindPopup:(_,opts)=>{popupOpts=opts;return o},openPopup:()=>o};return o}},
  showMessage:s=>msg=s,escapeHtml:s=>s,console,
  fetch: (...args)=>{fetchCalls++;return fetchFn(...args)}
 });
 vm.runInContext(code,ctx);
 return {ctx,input,fetchCalls:()=>fetchCalls,target:()=>target,marker:()=>marker,msg:()=>msg,popupOpts:()=>popupOpts};
}
test('exact original input is plotted without geocoding or auto-pan',async()=>{
 const m=setup('13.989961, 100.601418');
 await m.ctx.searchLocation();
 assert.deepEqual(m.marker(),[13.989961,100.601418]);
 assert.deepEqual(m.target(),[13.989961,100.601418,19]);
 assert.equal(m.fetchCalls(),0);
 assert.equal(m.popupOpts().autoPan,false);
});
test('space-separated decimal coordinate inputs work',async()=>{
 const m=setup('13.986107 100.607325');
 await m.ctx.searchLocation();assert.deepEqual(m.marker(),[13.986107,100.607325]);assert.equal(m.fetchCalls(),0);
});
test('reversed and invalid latitude rejected, not silently geocoded',async()=>{
 for (const raw of ['100.607325, 13.986107','91, 100','13, 181']){
  const m=setup(raw);await m.ctx.searchLocation();assert.equal(m.marker(),undefined);assert.equal(m.fetchCalls(),0);assert.match(m.msg(),/พิกัดไม่ถูกต้อง/);
 }
});
test('address search still navigates geocoded result',async()=>{
 const m=setup('รังสิต',async()=>({ok:true,json:async()=>[{lat:'13.99',lon:'100.60',display_name:'รังสิต, ปทุมธานี'}]}));
 await m.ctx.searchLocation();assert.equal(m.fetchCalls(),1);assert.deepEqual(m.marker(),[13.99,100.60]);
});
test('late geocoding result cannot jump away from subsequent numerical search',async()=>{
 let respond;
 const m=setup('รังสิต',()=>new Promise(r=>respond=r));
 const first=m.ctx.searchLocation();m.input.value='13.986107,100.607325';await m.ctx.searchLocation();
 respond({ok:true,json:async()=>[{lat:'13.99',lon:'100.60'}]});await first;
 assert.deepEqual(m.marker(),[13.986107,100.607325]);
});
