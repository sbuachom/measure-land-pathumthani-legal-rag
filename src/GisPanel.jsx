import React,{useEffect,useRef,useState} from 'react';
import './legalRag.css';
const COLORS={'สีชมพู':'#eb83ac','สีม่วง':'#8656b6','สีม่วงอ่อน':'#c7a7de','สีแดง':'#e14a45','สีส้ม':'#ef984e','สีเหลือง':'#e2c331','สีเขียว':'#66a960','สีเขียวอ่อน':'#a2c67e','สีเขียวมะกอก':'#83945b','สีเขียวมีกรอบ':'#40815b','สีน้ำเงิน':'#4574bc','สีเทา':'#a1a1aa','สีเทาอ่อน':'#d1d5db','สีขาว':'#f2f2f2'};
const NUM=n=>typeof n==='number'?n.toLocaleString('en-US',{maximumFractionDigits:2}):'—';
const STATE={single_zone:'อยู่ในผังเดียว',multiple_zones:'คาบเกี่ยวหลายโซน',partial:'ข้อมูลครอบคลุมไม่ครบ',conflict:'พบโซนซ้อนทับกัน',no_match:'ไม่พบขอบเขตผังในชุดข้อมูล'};
const context=()=>window.getLandMeasureLegalContext?.()||{geometry:null,revision:0};
const DEMOS={single:'แปลงสมมติ · สีเดียว',multi:'แปลงสมมติ · สองสี',gap:'แปลงสมมติ · ข้อมูลไม่ครบ'};
async function api(path,options){const r=await fetch('/api/v1/legal/gis/'+path,options);const d=await r.json();if(!r.ok)throw Error(d.message||d.error);return d;}
function OverlayDiagram({overlay}) {
 const canvas=useRef(null);
 useEffect(()=>{
  const c=canvas.current?.getContext('2d');if(!c)return;
  const ring=overlay.parcel_geometry.coordinates[0],xs=ring.map(p=>p[0]),ys=ring.map(p=>p[1]), xmin=Math.min(...xs),xmax=Math.max(...xs),ymin=Math.min(...ys),ymax=Math.max(...ys);
  const width=560,height=220,cos=Math.cos((ymin+ymax)/2*Math.PI/180),sx=(xmax-xmin)*cos,sy=ymax-ymin,scale=Math.min(508/(sx||1),178/(sy||1));
  const point=([x,y])=>[(width-sx*scale)/2+(x-xmin)*cos*scale,(height-sy*scale)/2+(ymax-y)*scale];
  const draw=(g,fill,stroke)=>{c.beginPath();for(const poly of (g.type==='Polygon'?[g.coordinates]:g.coordinates))for(const r of poly){r.forEach((p,i)=>{const [x,y]=point(p);i?c.lineTo(x,y):c.moveTo(x,y)});c.closePath();}if(fill){c.fillStyle=fill;c.fill('evenodd')}if(stroke){c.strokeStyle=stroke;c.lineWidth=2;c.stroke()}};
  c.clearRect(0,0,width,height);c.fillStyle='#f4f7fa';c.fillRect(0,0,width,height);
  draw(overlay.parcel_geometry,'#cbd5e1',null);
  overlay.zones.forEach(z=>draw(z.intersection_geometry,COLORS[z.zone_color]||'#a1a1aa','#fff'));
  draw(overlay.parcel_geometry,null,'#183b5f');
 },[overlay]);
 return <div><canvas ref={canvas} width="560" height="220" style={{width:'100%',height:'auto',borderRadius:8}} aria-label="แผนภาพพื้นที่ทับซ้อนของแต่ละโซน"></canvas><p className="legal-small">รูปขอบเขต GIS {overlay.synthetic?'สมมติ · ไม่ใช่ตำแหน่งจริง':'จากชุดข้อมูลที่ใช้ตรวจ'} · พื้นที่เทา = ยังไม่ระบุโซนหรือซ้อนทับ</p></div>
}
export function GisOverlayReport({overlay}){
 if(!overlay)return null;
 return <section className="gis-report">
 <p className="legal-warning">{overlay.synthetic?'ข้อมูล GIS สมมติ — ห้ามใช้กับทรัพย์จริง':overlay.unverified_import?'ไฟล์นำเข้าโดยผู้ใช้ — ยังไม่ยืนยัน DPT':'ชั้นข้อมูลอ้างอิงตามรุ่นที่ติดตั้ง — ยังไม่ใช่ผลรับรอง DPT'}</p>
 <h3>{STATE[overlay.status]||overlay.status}</h3>
 <div className="legal-kpis"><div><small>พื้นที่แปลง (UTM)</small><b>{NUM(overlay.parcel_area_m2)} ตร.ม.</b></div><div><small>GIS ครอบคลุม</small><b>{NUM(overlay.coverage_pct)}%</b></div><div><small>ไม่ครอบคลุม</small><b>{NUM(overlay.uncovered_pct)}%</b></div><div><small>ซ้อนทับ/ขัดแย้ง</small><b>{NUM(overlay.conflict_pct)}%</b></div></div>
 <OverlayDiagram overlay={overlay}/>
 <div className="gis-bar" aria-label="สัดส่วนพื้นที่ทับซ้อน">{overlay.zones.map((z,i)=><span key={i} style={{width:z.share_pct+'%',background:COLORS[z.zone_color]||'#aaa'}}/>)}<span style={{width:overlay.uncovered_pct+'%',background:'#cbd5e1'}}/><span style={{width:overlay.conflict_pct+'%',background:'#334155'}}/></div>
 {overlay.zones.map((z,i)=><div className="gis-zone" key={i}><span className="gis-swatch" style={{background:COLORS[z.zone_color]||'#aaa'}}/><div><b>{z.zone_color} · บริเวณ {z.zone_code}</b><small>{z.routing.plan_name}</small></div><div className="gis-value"><b>{NUM(z.share_pct)}%</b><small>{NUM(z.area_m2)} ตร.ม.</small></div></div>)}
 <p className="legal-warning">{overlay.warning}</p><p className="legal-small">แหล่งข้อมูล: {overlay.dataset.source_label}{overlay.dataset.data_date?' · วันที่ข้อมูล '+overlay.dataset.data_date:''} {overlay.dataset.source_url&&<a href={overlay.dataset.source_url} target="_blank" rel="noreferrer">แหล่งอ้างอิง</a>}</p>
 </section>
}
export default function GisPanel({onClose,onLegal,onManual}){
 const [mode,setMode]=useState('actual'),[demoCase,setDemoCase]=useState('multi'),[result,setResult]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[status,setStatus]=useState(null),[file,setFile]=useState(null),[ctx,setCtx]=useState(context);
 const epoch=useRef(0),controller=useRef(null);
 const clear=()=>{controller.current?.abort();epoch.current++;setBusy(false);setResult(null);setError('');};
 useEffect(()=>{let active=true;api('status').then(v=>{if(active)setStatus(v)}).catch(()=>{if(active)setStatus({status:'not_ready',message:'เชื่อมต่อ GIS API ไม่ได้'})});
  const change=()=>{clear();setCtx(context())};
  window.addEventListener('land-measure-parcel-changed',change);
  return()=>{active=false;controller.current?.abort();epoch.current++;window.removeEventListener('land-measure-parcel-changed',change)};
 },[]);
 const switchMode=m=>{clear();setMode(m);setCtx(context())};
 async function run(){
  clear();const v=++epoch.current;setBusy(true);const ac=new AbortController();controller.current=ac;
  const timeout=setTimeout(()=>ac.abort(),20000);
  try{
    const snapshot=context();let body={mode};
    if(mode==='demo')body.demo_case=demoCase;
    else{if(!snapshot.geometry)throw Error('กรุณาวาดหรือเลือกขอบเขตที่ดินก่อน');body.geometry=snapshot.geometry;}
    if(mode==='import'){if(!file)throw Error('กรุณาเลือกไฟล์ GeoJSON');if(file.size>10*1024*1024)throw Error('ไฟล์เกิน 10 MB กรุณาตัดเฉพาะพื้นที่ศึกษา');body.dataset=JSON.parse(await file.text());body.source_label=file.name.slice(0,200);}
    const data=await api('lookup',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),signal:ac.signal});
    if(v===epoch.current)setResult(data)
  }catch(e){if(v===epoch.current)setError(e.name==='AbortError'?'หยุดรอ GIS หลังครบ 20 วินาที':e.message)}
  finally{clearTimeout(timeout);if(v===epoch.current)setBusy(false)}
 }
 return <aside className="legal-panel" role="dialog" aria-label="GIS Zoning"><header className="legal-header"><div><small>MEASURE LAND · PATHUM THANI</small><h2>ตรวจผังเมือง GIS</h2><p>ตรวจทับซ้อนด้วย Polygon · ไม่ต้องใช้ Chrome</p></div><button aria-label="ปิด GIS" onClick={onClose}>×</button></header><div className="legal-body">
 <div className="legal-tabs">{[['actual','ข้อมูลอ้างอิง'],['import','นำเข้า GeoJSON'],['demo','สาธิต GIS']].map(([m,label])=><button key={m} className={mode===m?'active':''} onClick={()=>switchMode(m)}>{label}</button>)}</div>
 {mode==='actual'?<><p className="legal-warning">{status?.status==='ready'?'ชุดข้อมูลอ้างอิงพร้อม · '+NUM(status.feature_count)+' ขอบเขต':status?.message||'กำลังตรวจสถานะชุดข้อมูลอ้างอิง…'}</p>{status?.status!=='ready'&&<p className="legal-small">ยังไม่มีชั้นข้อมูลผังสีจริง กรณีมีไฟล์ GIS ให้ใช้แท็บนำเข้า หรือสาธิตด้วยข้อมูลสมมติได้ ขอบเขตโฉนดที่แสดงบนแผนที่ไม่ใช่ผังสี</p>}</>:mode==='import'?<><p className="legal-warning">นำเข้าเฉพาะชั้นผังเมือง GeoJSON WGS84 ที่มี plan_name, zone_code, zone_color (ไม่ใช่ไฟล์ขอบเขตโฉนด) · ไม่เก็บเป็นข้อมูลอ้างอิงจริง</p><label>ไฟล์ GeoJSON <input type="file" accept=".geojson,.json,application/geo+json" onChange={e=>{clear();setFile(e.target.files[0]||null)}}/></label><a className="legal-small" href="/api/v1/legal/gis/sample">ดาวน์โหลดตัวอย่างโครงสร้างไฟล์ (สมมติ)</a></>:<><p className="legal-warning">ใช้รูปแปลงและโซนสมมติ แยกจากแปลงจริงบนแผนที่</p><label>กรณีทดสอบ<select value={demoCase} onChange={e=>{clear();setDemoCase(e.target.value)}}>{Object.entries(DEMOS).map(([k,label])=><option key={k} value={k}>{label}</option>)}</select></label></>}
 {mode!=='demo'&&<p className="legal-small">{ctx.geometry?'รับ Polygon แล้ว · '+(ctx.geometry.coordinates[0].length-1)+' จุดมุม':'ยังไม่มี Polygon — วาดหรือเลือกขอบเขตบนแผนที่'}</p>}
 <button className="legal-run" onClick={run} disabled={busy||(mode!=='demo'&&!ctx.geometry)||(mode==='import'&&!file)}>{busy?'กำลังคำนวณการทับซ้อน…':'ตรวจขอบเขต GIS'}</button>
 {error&&<p className="legal-error" role="alert">{error}</p>}
 <GisOverlayReport overlay={result}/>
 {result?.zones?.length>0&&<button className="legal-run" onClick={()=>onLegal({mode:mode==='demo'?'gis_demo':mode==='import'?'gis_import':'gis',gisDemoCase:demoCase,gisLookupId:result.lookup_id})}>ตรวจ PDF กฎหมายตามโซน</button>}
 <button className="legal-secondary" onClick={onManual}>กรอกผังจาก DPT เอง → Legal RAG</button>
 </div></aside>
}
