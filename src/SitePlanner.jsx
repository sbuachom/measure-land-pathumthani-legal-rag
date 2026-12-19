import React,{useMemo,useRef,useState} from 'react';
import {createLocalFrame,generateLayout,exportLayout,defaults,suggestLayout} from './sitePlannerEngine.mjs';
import './sitePlanner.css';
const n=(v,d=0)=>Number(v).toLocaleString('en-US',{maximumFractionDigits:d});
const pct=(v,total)=>total>0?n(v/total*100,1)+'%':'—';
const colors={lot:'#91b5cf',road:'#5c6d7d',park:'#83bd93',reserve:'#e2c486'};
const labels={lot:'แปลงขาย',road:'ถนนภายใน',park:'พื้นที่สวนสมมติ',reserve:'กันพื้นที่'};
const types={detached:'บ้านเดี่ยว',semi_detached:'บ้านแฝด',townhouse:'บ้านแถว'};
const limits={width:[3,60,1],depth:[5,100,1],road:[3,30,1],buffer:[0,30,0.5],rotation:[0,359,1],shiftX:[0,100,0.5],shiftY:[-100,100,0.5],parkPct:[0,50,1]};
const fieldLabels={width:'หน้ากว้างแปลงย่อย',depth:'ความลึกแปลงย่อย',road:'เขตทางภายใน (สมมติ)',buffer:'ระยะเว้นจากแนวเขต (สมมติ)',rotation:'หมุนแนวผัง',shiftX:'เลื่อนแนวผัง X',shiftY:'เลื่อนแนวผัง Y',parkPct:'เป้าหมายสวน % ของที่ดิน (สมมติ)'};
const units={width:'ม.',depth:'ม.',road:'ม.',buffer:'ม.',rotation:'°',shiftX:'ม.',shiftY:'ม.',parkPct:'%'};
function initial(summary){const site=summary.site||{},type=summary.selected_use||'detached';const w=type==='townhouse'?4:type==='semi_detached'?8:10;
 const fit=(v,key,def)=>Number.isFinite(v)?Math.max(limits[key][0],Math.min(limits[key][1],v)):def;
 const width=fit(site.plot_width_m,'width',w),depth=fit(site.plot_depth_m,'depth',site.plot_area_wa?site.plot_area_wa*4/width:20);
 const start={...defaults,width,depth,road:fit(summary.road_check?.required_width_m,'road',8)};
 try{return suggestLayout(createLocalFrame(site.geometry?.geometry),start)}catch{return start}
}
function bounds(points){const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]),x=Math.min(...xs),y=Math.min(...ys),w=Math.max(...xs)-x,h=Math.max(...ys)-y,pad=Math.max(w,h)*.06+1;return [x-pad,y-pad,w+pad*2,h+pad*2]}
const points=p=>p.map(x=>x.join(',')).join(' ');
function Plan2D({layout,onToggle,onDrag}){
 const ref=useRef(null),drag=useRef(null);const transform=([x,y])=>[x,-y],shape=quad=>points(quad.map(transform)),view=bounds(layout.boundary.map(transform));
 function coordinate(e){let pt=ref.current.createSVGPoint();pt.x=e.clientX;pt.y=e.clientY;return pt.matrixTransform(ref.current.getScreenCTM().inverse())}
 function down(e){if(e.target.closest('[data-lot]'))return;const p=coordinate(e);drag.current={p,x:layout.params.shiftX,y:layout.params.shiftY,a:layout.params.rotation*Math.PI/180};ref.current.setPointerCapture(e.pointerId)}
 function move(e){if(!drag.current)return;const d=drag.current,p=coordinate(e),dx=p.x-d.p.x,dy=-(p.y-d.p.y),c=Math.cos(d.a),s=Math.sin(d.a);onDrag(Math.max(0,Math.min(100,d.x+dx*c+dy*s)),Math.max(-100,Math.min(100,d.y-dx*s+dy*c)))}
 function up(){drag.current=null}
 return <svg ref={ref} className="sp-plan" viewBox={view.join(' ')} role="group" aria-label="ผังจัดสรร 2D บนขอบเขตแปลง" onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
  <defs><pattern id="sp-grid" width="10" height="10" patternUnits="userSpaceOnUse"><path d="M 10 0 L 0 0 0 10" fill="none" stroke="#c4cfdb" strokeWidth=".18"/></pattern></defs>
  <rect x={view[0]} y={view[1]} width={view[2]} height={view[3]} fill="url(#sp-grid)"/>
  <polygon points={shape(layout.boundary)} fill="#eef2e7" stroke="#28445a" strokeWidth="1.8" vectorEffect="non-scaling-stroke"/>
  {layout.roads.map(l=><polygon key={l.id} points={shape(l.quad)} fill={colors.road}/>)}
  {layout.lots.map((l,i)=><g key={l.id} data-lot={l.id} tabIndex={0} role="button" aria-label={`${labels[l.kind]} ${i+1} ${n(l.area/4,1)} ตารางวา · คลิกเปลี่ยนประเภท`} onClick={()=>onToggle(l)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onToggle(l)}}}>
   <polygon points={shape(l.quad)} fill={colors[l.kind]} stroke="#fff" strokeWidth=".7" vectorEffect="non-scaling-stroke"/><title>{labels[l.kind]} · {n(l.area/4,1)} ตร.ว.</title>
   {l.kind==='lot'&&<polygon points={shape(l.quad.map(p=>{const cc=l.quad.reduce((a,v)=>[a[0]+v[0]/4,a[1]+v[1]/4],[0,0]);return [cc[0]+(p[0]-cc[0])*.53,cc[1]+(p[1]-cc[1])*.54]}))} fill="#edf7ff" stroke="#58758c" strokeWidth=".4" vectorEffect="non-scaling-stroke" pointerEvents="none"/>}
  </g>)}
 </svg>
}
// Lightweight orthographic massing. No WebGL, no map tiles, loaded only when requested.
function PlanIso({layout,angle}){
 const a=angle*Math.PI/180,c=Math.cos(a),s=Math.sin(a);const proj=([x,y],height=0)=>{const u=x*c-y*s,v=x*s+y*c;return [u,(-v)*.55-height*.78]};
 const all=[...layout.boundary.map(p=>proj(p)),...layout.lots.flatMap(l=>l.quad.map(p=>proj(p,6)))],view=bounds(all);
 const sort=(feature)=>feature.quad.reduce((acc,p)=>acc+proj(p)[1],0)/4;
 const buildings=layout.lots.filter(l=>l.kind==='lot').map(l=>{const cen=l.quad.reduce((a,p)=>[a[0]+p[0]/4,a[1]+p[1]/4],[0,0]);return {...l,quad:l.quad.map(p=>[cen[0]+(p[0]-cen[0])*.52,cen[1]+(p[1]-cen[1])*.54])}}).sort((a,b)=>sort(a)-sort(b));
 return <svg className="sp-plan" viewBox={view.join(' ')} role="img" aria-label="มุมมองมวลบ้านสามมิติเชิงสาธิต">
 <polygon points={points(layout.boundary.map(p=>proj(p)))} fill="#e9f1e5" stroke="#24435b" strokeWidth="1.5" vectorEffect="non-scaling-stroke"/>
 {[...layout.roads,...layout.lots].map(l=><polygon key={l.id} points={points(l.quad.map(p=>proj(p)))} fill={colors[l.kind]} stroke="#fff" strokeWidth=".4" vectorEffect="non-scaling-stroke"/>)}
 {buildings.map(l=>{const q=l.quad,ground=q.map(p=>proj(p)),top=q.map(p=>proj(p,6));const sides=q.map((_,i)=>[ground[i],ground[(i+1)%4],top[(i+1)%4],top[i]]).sort((x,y)=>x.reduce((s,p)=>s+p[1],0)-y.reduce((s,p)=>s+p[1],0));return <g key={l.id}>{sides.map((side,i)=><polygon key={i} points={points(side)} fill={i%2?'#7092ab':'#98b4c8'} stroke="#536e85" strokeWidth=".35" vectorEffect="non-scaling-stroke"/>)}<polygon points={points(top)} fill="#f1f7fa" stroke="#536e85" strokeWidth=".5" vectorEffect="non-scaling-stroke"/></g>})}
 </svg>
}
function Metric({label,value,sub}){return <div className="sp-metric"><small>{label}</small><strong>{value}</strong>{sub&&<span>{sub}</span>}</div>}
export default function SitePlanner({summary,runId,onClose}){
 const [params,setParams]=useState(()=>initial(summary)),[overrides,setOverrides]=useState({}),[view,setView]=useState('2d'),[camera,setCamera]=useState(35),[saved,setSaved]=useState([]);
 const source=summary.site?.geometry?.geometry,blocked=summary.screening_status==='prohibition_candidate';
 const frameResult=useMemo(()=>{try{return {frame:createLocalFrame(source)}}catch(e){return {error:e.message}}},[source]);
 const calculated=useMemo(()=>{if(frameResult.error)return frameResult;try{return {frame:frameResult.frame,layout:generateLayout(frameResult.frame,params,overrides)}}catch(e){return {error:e.message}}},[frameResult,params,overrides]);
 const {layout,frame,error}=calculated;
 const change=(k,v)=>{setParams(prev=>({...prev,[k]:Number(v)}));setOverrides({})};
 const drag=(x,y)=>{setParams(prev=>({...prev,shiftX:x,shiftY:y}));setOverrides({})};
 const toggle=l=>setOverrides(o=>({...o,[l.id]:l.kind==='lot'?'park':l.kind==='park'?'reserve':'lot'}));
 const snapshot=()=>setSaved(prev=>[...prev.slice(-2),{params:{...params},overrides:{...overrides},units:layout.units,area:layout.saleable,pct:pct(layout.saleable,layout.area),id:Date.now()}]);
 function download(){const data=exportLayout(frame,layout);data.properties={...data.properties,run_id:runId,selected_use:summary.selected_use,zoning:summary.zoning?.zone_code||null,screening_status:summary.screening_status,warning:'Conceptual only. Not a surveyed or approved subdivision.'};const a=document.createElement('a'),url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/geo+json'}));a.href=url;a.download='concept-site-plan.geojson';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000)}
 const legalMin=summary.lot_check?.minimum_area_wa,legalDim=summary.lot_check?.minimum_dimension_m;
 const below=legalMin!=null&&(params.width*params.depth/4<legalMin||(legalDim!=null&&(params.width<legalDim||(summary.selected_use==='detached'&&params.depth<legalDim))));
 const status=summary.screening_status;
 return <div className="sp-overlay" role="dialog" aria-modal="true" aria-label="Interactive Site Planner">
 <header className="sp-header"><div><p>LAND MEASURE / DEVELOPMENT</p><h2>Interactive Site Planner</h2></div><button onClick={onClose} aria-label="ปิดการจัดผัง">กลับสรุปผล RAG ✕</button></header>
 {blocked||error?<div className="sp-unavailable"><h3>{blocked?'ระงับการสร้างผังเพื่อพัฒนา':'ยังสร้างผังไม่ได้'}</h3><p>{blocked?'ผล RAG พบข้อห้ามในตัวบทฉบับที่ตรวจสอบ กรุณาตรวจยืนยันก่อนจัดผัง':error}</p><button onClick={onClose}>กลับผลตรวจ</button></div>:<>
 <div className="sp-notice"><b>ผังแนวคิดเท่านั้น</b> · {summary.selected_use_label||types[summary.selected_use]} · {summary.zoning?.zone_color||'สีผังยังไม่ยืนยัน'} {summary.zoning?.zone_code||''} · {status==='residential_candidate'?'พบการใช้เพื่ออยู่อาศัยในเอกสาร · รอยืนยัน':status==='conditional_candidate'?'พบเงื่อนไขในเอกสาร · รอยืนยัน':'ผลกฎหมายยังไม่ยืนยัน'} · ห้ามถือเป็นจำนวนบ้านที่อนุญาต</div>
 <div className="sp-body"><aside className="sp-controls"><h3>ตั้งค่าการจัดผัง</h3><p>ปรับตัวเลขเพื่อทดลองทางเลือก ทุกรายการเป็นสมมติฐานออกแบบ</p>
 {Object.entries(limits).map(([k,[min,max,step]])=><label className="sp-control" key={k}><span>{fieldLabels[k]}<strong>{n(params[k],1)} {units[k]}</strong></span><input aria-label={fieldLabels[k]} type="range" min={min} max={max} step={step} value={params[k]} onChange={e=>change(k,e.target.value)}/></label>)}
 <div className="sp-box"><b>ขนาดแปลงย่อย {n(params.width*params.depth/4,1)} ตร.ว.</b>{legalMin!=null&&<small>ข้ออ้างอิงขนาดเดิม: {n(legalMin)} ตร.ว. {legalDim!=null?`มิติ ${legalDim} ม.`:''} (จากผล RAG เดิม รอยืนยัน)</small>}{below&&<strong className="sp-warning">ขนาดต่ำกว่าเกณฑ์คัดกรองที่พบ ต้องตรวจข้อยกเว้น/แก้ผัง</strong>}<small>ถนนที่จำลองภายในไม่ใช่ความกว้างเขตทางสาธารณะจริง</small></div>
 <button className="sp-secondary" onClick={()=>{setParams(suggestLayout(frame,params));setOverrides({});setView('2d')}}>ลองจัดแนวผังอัตโนมัติ</button><button className="sp-secondary" onClick={()=>{setParams(initial(summary));setOverrides({});setView('2d')}}>คืนค่าตั้งต้น</button>
 </aside><section className="sp-main"><div className="sp-map-toolbar"><div className="sp-segment"><button className={view==='2d'?'active':''} onClick={()=>setView('2d')}>ผัง 2D</button><button className={view==='3d'?'active':''} onClick={()=>setView('3d')}>มวลอาคาร 3D</button></div><span>{view==='2d'?'ลากพื้นแผนเพื่อเลื่อนกริด · คลิกแปลงเพื่อเปลี่ยนการใช้':'มุมมองจำลองแบบฉายภาพ · ความสูงแสดงเพื่อให้เห็นมวลเท่านั้น'}</span></div>
 <div className="sp-canvas">{view==='2d'?<Plan2D layout={layout} onToggle={toggle} onDrag={drag}/>:<PlanIso layout={layout} angle={camera}/>}<div className="sp-north">{view==='2d'?'↑ N':'มุมมองแนวคิด'}</div></div>
 {view==='3d'&&<label className="sp-camera">หมุนมุมมอง <input type="range" aria-label="หมุนมุมมองสามมิติ" min="0" max="359" value={camera} onChange={e=>setCamera(Number(e.target.value))}/></label>}
 <div className="sp-legend">{Object.entries(labels).map(([k,label])=><span key={k}><i style={{background:colors[k]}}/>{label}</span>)}<span><i style={{background:'#eef2e7',border:'1px solid #93a09a'}}/>ส่วนที่ยังไม่จัดวาง</span></div>
 <div className="sp-actions"><button onClick={snapshot}>เก็บทางเลือก ({saved.length}/3)</button><button onClick={download}>Export GeoJSON</button></div>
 {saved.length>0&&<div className="sp-saved">{saved.map((s,i)=><button key={s.id} onClick={()=>{setParams(s.params);setOverrides(s.overrides)}}>ทางเลือก {i+1}<b>{s.units} แปลง · {s.pct}</b><small>คลิกเรียกคืน</small></button>)}</div>}
 </section><aside className="sp-results"><h3>ผลจากผังที่วางได้จริง</h3><Metric label="จำนวนแปลงขายเชิงแบบจำลอง" value={`${layout.units} แปลง`}/><Metric label="พื้นที่ขาย" value={`${n(layout.saleable,1)} ตร.ม.`} sub={pct(layout.saleable,layout.area)+' ของที่ดิน'}/><Metric label="ถนนภายใน" value={`${n(layout.roadArea,1)} ตร.ม.`} sub={pct(layout.roadArea,layout.area)}/><Metric label="สวนสมมติ" value={`${n(layout.park,1)} ตร.ม.`} sub={pct(layout.park,layout.area)}/><Metric label="พื้นที่กันไว้ / ยังไม่ได้จัดวาง" value={`${n(layout.other+layout.reserve,1)} ตร.ม.`}/><div className="sp-bar" aria-label="สัดส่วนพื้นที่">{[[layout.saleable,'lot'],[layout.roadArea,'road'],[layout.park,'park'],[layout.reserve,'reserve'],[layout.other,'other']].map(([a,k])=><i key={k} style={{width:`${a/layout.area*100}%`,background:colors[k]||'#e2e7dc'}}/>)}</div><small>รวมจาก Polygon ประมาณ {n(layout.area,1)} ตร.ม. (ระบบพิกัดท้องถิ่น)</small>
 {layout.park+1e-6<layout.parkTarget&&<p className="sp-warning">สวนที่วางได้ต่ำกว่าเป้าหมายที่ตั้ง</p>}{layout.truncated&&<p className="sp-warning">จำกัดจำนวน/เวลาคำนวณเพื่อความเร็ว ผลยังไม่ครบแปลงใหญ่</p>}{layout.units===0&&<p className="sp-warning">ยังจัดแปลงไม่ได้ ลองหมุนผัง ลดขนาด หรือเลื่อนแนว</p>}
 <p className="sp-note">ถนนเป็นกริดภายในเชิงแนวคิด ยังไม่ยืนยันทางเข้าออกจริง รัศมีกลับรถ สาธารณูปโภค ภาระจำยอม หรือข้อกำหนดสวน ไม่ใช่การรับรองแบบจัดสรร</p>
 </aside></div></>}
 </div>
}
