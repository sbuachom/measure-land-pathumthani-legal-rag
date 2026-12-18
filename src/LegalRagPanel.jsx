import React,{useEffect,useRef,useState} from 'react';
import './legalRag.css';
import DevelopmentSummary,{DevelopmentInputs,initialSummaryFacts,packSummaryFacts} from './DevelopmentSummary.jsx';
const ORIGIN='http://127.0.0.1:5000';
const API=ORIGIN+'/api/v1/legal';
const STATUS={eligible:'เข้าเกณฑ์สมมติ',conditional:'มีเงื่อนไขสมมติ',prohibited:'พบข้อห้ามสมมติ',needs_info:'ข้อมูลไม่เพียงพอ',residential_candidate:'พบการใช้เพื่ออยู่อาศัย · รอยืนยัน',prohibition_candidate:'พบข้อห้ามในฉบับต้นฉบับ',conditional_candidate:'พบเงื่อนไขในฉบับต้นฉบับ',unknown:'ยังสรุปไม่ได้'};
const DEN={entire_zone:'พื้นที่ทั้งบริเวณผัง',permit_parcel:'แปลงที่ยื่นขออนุญาต',whole_subdivision_project:'พื้นที่โครงการจัดสรรทั้งหมด',saleable_area:'พื้นที่จัดจำหน่าย',unknown:'ฐานไม่ทราบ'};
const KIND={minimum_open_space:'ที่ว่างขั้นต่ำ',minimum_common_area:'ส่วนกลางขั้นต่ำ',maximum:'สัดส่วนสูงสุด',other_use_maximum:'โควตากิจการอื่น'};
function current(){return window.getLandMeasureLegalContext?.()||{geometry:null,dptJobId:null,revision:0}}
async function api(path,options){const response=await fetch(API+path,options);const data=await response.json();if(!response.ok)throw Error(data.message||data.error||'เกิดข้อผิดพลาด');return data}
function Evidence({item}){
 return <div className="legal-evidence" id={'ev-'+item.id}><b>{item.document}</b><small>{item.synthetic?'เอกสารสมมติ':(item.extraction==='ocr_unverified'?'OCR ยังไม่ตรวจทาน · ต้องเปิด PDF เทียบต้นฉบับ':'ข้อความจาก PDF · ยังไม่ยืนยันฉบับปัจจุบัน')}{item.clause?' · ข้อ '+item.clause:''}{item.page?' · PDF หน้า '+item.page:''}</small><p>{item.text}</p><small>{item.synthetic?'Source: '+item.source:<><a href={ORIGIN+item.local_pdf} target="_blank" rel="noreferrer">เปิด PDF หน้าอ้างอิง</a> · <a href={item.source} target="_blank" rel="noreferrer">แหล่งเอกสาร</a></>} {item.retrieval_score!=null?' · score '+item.retrieval_score:''}</small><small>รหัสหลักฐาน: {item.id}</small></div>
}
function UseCard({item,synthetic}){
 let screen=item.screening_status;
 return <article className="legal-result"><h3>{item.label}</h3><span className={'legal-status '+(synthetic?item.status:screen||'needs_info')}>{STATUS[synthetic?item.status:screen]||STATUS.needs_info}</span>
 {item.reason&&<p className="legal-small">{item.reason}</p>}
 {!synthetic&&<><div className="legal-kpis"><div><small>พื้นที่จัดสรรได้ตามกฎหมายของแปลง</small><b>{item.parcel_legal_developable_pct==null?'ยังคำนวณไม่ได้':item.parcel_legal_developable_pct+'%'}</b></div><div><small>พื้นที่ขายสุทธิ</small><b>{item.saleable_pct==null?'ต้องมีผังโครงการ':item.saleable_pct+'%'}</b></div></div>
 {!!item.percentages?.length&&<><h4>เปอร์เซ็นต์ที่พบในตัวบท (คนละฐาน)</h4>{item.percentages.map((p,i)=><div className="legal-limit" key={i}><strong>{p.value}%</strong><div><b>{KIND[p.kind]||p.kind} · {DEN[p.denominator]}</b><p>{p.applies_to}</p>{p.hypothetical_area_m2!=null&&<small>ตัวอย่างสมมุติ: {p.hypothetical_area_m2.toLocaleString()} ตร.ม.</small>}<small>อ้างอิง {p.citation_id}</small></div></div>)}</>}
 {!!item.conditions?.length&&<><h4>เงื่อนไขที่ต้องตรวจ</h4><ul className="legal-condition">{item.conditions.map((c,i)=><li key={i}>{c.text}<small>อ้างอิง {c.citation_id}</small></li>)}</ul></>}
 {!!item.evidence?.length&&<details><summary>หลักฐาน PDF ({item.evidence.length} รายการ)</summary>{item.evidence.map(e=><Evidence key={e.id} item={e}/>)}</details>}
 {!!item.model?.claims?.length&&<details><summary>ข้อสังเกตจาก Qwen (ยังไม่ชี้ขาด)</summary>{item.model.claims.map((c,i)=><p key={i}>{c.explanation}<small> · {c.citation_id}</small></p>)}</details>}
 {item.model&&<p className="legal-small">LLM: {item.model.status}</p>}</>}
 {(item.zones||[]).map(z=><details key={z.zone}><summary>{z.zone} — {STATUS[z.status]}</summary><p className="legal-small">{z.reason}</p>{(z.checks||[]).map((c,i)=><p className="legal-small" key={i}>เงื่อนไขสมมติ: {c.condition.field} {c.condition.op} {c.condition.value} {c.condition.unit} · ข้อมูล: {c.actual??'ไม่ทราบ'} · {c.result}</p>)}{(z.evidence||[]).map(e=><Evidence key={e.id} item={e}/>)}</details>)}
 </article>
}
export default function LegalRagPanel({onClose,autoRun=false}){
 const [mode,setMode]=useState('actual'),[cases,setCases]=useState([]),[pdfCases,setPdfCases]=useState([]),[caseId,setCaseId]=useState(''),[pdfId,setPdfId]=useState('nongsuea-green'),[context,setContext]=useState(current),[road,setRoad]=useState(''),[nonpark,setNonpark]=useState(''),[analysisDate,setAnalysisDate]=useState(()=>new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Bangkok'}).format(new Date())),[result,setResult]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(false),[health,setHealth]=useState(null);
 const [manualPlan,setManualPlan]=useState(''),[manualCode,setManualCode]=useState(''),[manualColor,setManualColor]=useState('');
 const [summaryFacts,setSummaryFacts]=useState({...initialSummaryFacts});
 const epoch=useRef(0);
 const invalidate=()=>{epoch.current++;setResult(null);setError('');setBusy(false)};
 useEffect(()=>{
   let alive=true;
   api('/cases').then(items=>{if(alive){setCases(items);setCaseId(items[0]?.case_id||'')}}).catch(e=>{if(alive)setError('เชื่อม Legal API ไม่ได้: '+e.message)});
   api('/pdf-cases').then(items=>{if(alive)setPdfCases(items)}).catch(()=>{});
   api('/health').then(h=>{if(alive)setHealth(h)}).catch(()=>{});
   const changed=()=>{setContext(current());setSummaryFacts({...initialSummaryFacts});setRoad('');setNonpark('');setManualPlan('');setManualCode('');setManualColor('');invalidate()};
   window.addEventListener('land-measure-parcel-changed',changed);
   if(autoRun&&current().geometry&&current().dptJobId)run();
   return ()=>{alive=false;epoch.current++;window.removeEventListener('land-measure-parcel-changed',changed)};
 },[]);
 const fixture=cases.find(c=>c.case_id===caseId);
 function switchMode(next){invalidate();setMode(next);setNonpark(next==='pdf_demo'?'4000':'');setRoad(next==='demo'?(fixture?.facts.road_width_m??''):'');setSummaryFacts({...initialSummaryFacts});setContext(current())}
 async function run(){
   invalidate();const version=++epoch.current;setBusy(true);const snapshot=current();
   try{
     const payload=mode==='demo'?{mode,case_id:caseId,road_width_m:road===''?null:Number(road)}:mode==='manual_review'?{mode,geometry:snapshot.geometry,plan_name:manualPlan,zone_code:manualCode,zone_color:manualColor,analysis_date:analysisDate,...(nonpark!==''?{layout_nonpark_m2:Number(nonpark)}:{})}:mode==='pdf_demo'?{mode,case_id:pdfId,analysis_date:analysisDate,...(nonpark!==''?{layout_nonpark_m2:Number(nonpark)}:{})}:{mode,geometry:snapshot.geometry,dpt_job_id:snapshot.dptJobId||null,analysis_date:analysisDate,road_width_m:road===''?null:Number(road),...(nonpark!==''?{layout_nonpark_m2:Number(nonpark)}:{})};
     if((mode==='actual'||mode==='manual_review')&&!snapshot.geometry)throw Error('กรุณาวาดขอบเขต Measure Land ก่อน');
     if(mode!=='demo'){payload.summary_facts=packSummaryFacts(summaryFacts);payload.road_width_m=road===''?null:Number(road)}
     const data=await api('/assess',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
     if(version===epoch.current)setResult(data)
   }catch(e){if(version===epoch.current)setError(e.message)}finally{if(version===epoch.current)setBusy(false)}
 }
 function saveResult(){const a=document.createElement('a');const blob=new Blob([JSON.stringify(result,null,2)],{type:'application/json'});a.href=URL.createObjectURL(blob);a.download='Legal_RAG_'+result.run_id+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)}
 return <aside className={'legal-panel'+(result?.development_summary?' ds-expanded':'')} role="dialog" aria-label="Legal RAG">
 <header className="legal-header"><div><small>MEASURE LAND · PATHUM THANI</small><h2>Legal RAG</h2><p>ตรวจ PDF กฎหมายจัดสรรที่อยู่อาศัยแนวราบ</p></div><button onClick={onClose} aria-label="ปิด Legal RAG">×</button></header>
 <div className="legal-body">
 <div className="legal-tabs"><button className={mode==='actual'?'active':''} onClick={()=>switchMode('actual')}>แปลงจริง · PDF</button><button className={mode==='manual_review'?'active':''} onClick={()=>switchMode('manual_review')}>กรอกผังเอง</button><button className={mode==='pdf_demo'?'active':''} onClick={()=>switchMode('pdf_demo')}>สาธิต PDF จริง</button><button className={mode==='demo'?'active':''} onClick={()=>switchMode('demo')}>สาธิต · 100 แปลงสมมติ</button></div>
 <p className="legal-warning">{mode==='actual'?'DPT ส่งสีและหมายเลขเท่านั้น · RAG ค้นตัวบทจริง ผลเป็นเบื้องต้นจนกว่าจะตรวจฉบับปัจจุบันและ overlay ทั้งแปลง':mode==='manual_review'?'ใช้สีและหมายเลขที่กรอกเองเพื่อค้น PDF เบื้องต้น ไม่ใช่ผล DPT ที่ยืนยันตำแหน่ง':mode==='pdf_demo'?'สมมุติบริเวณและโครงการ 10 ไร่ ใช้ PDF ตัวบทจริงเพื่อทดสอบข้อกฎหมาย ไม่ได้ตรวจตำแหน่งจริง':'ข้อมูลแปลง เขตผังเมือง และข้อกฎหมายทั้งหมดในโหมดนี้เป็นเรื่องสมมติ ห้ามใช้กับทรัพย์จริง'}</p>
 {mode==='actual'?<div className="legal-form"><div><b>ขอบเขตจาก Measure Land</b><p>{context.geometry?'รับ Polygon แล้ว · '+(context.geometry.coordinates[0].length-1)+' จุดมุม':'ยังไม่มี Polygon — วาดแปลงบนแผนที่ก่อน'}</p><p className="legal-small">{context.dptJobId?'มีผลจุด DPT สำหรับแปลงนี้':'ปิดแผงแล้วกดตรวจสอบการใช้งานเพื่อรับผัง'}</p><button className="legal-secondary" onClick={()=>{invalidate();setContext(current())}}>รีเฟรชข้อมูลแปลง</button></div></div>:mode==='manual_review'?<div className="legal-form"><p>{context.geometry?'รับ Polygon แล้ว':'วาดขอบเขตแปลงก่อน'}</p><label>ชื่อผังเมืองตาม DPT<input value={manualPlan} onChange={e=>{setManualPlan(e.target.value);invalidate()}} placeholder="ชื่อผังเต็มและปี พ.ศ." /></label><label>หมายเลขบริเวณ<input value={manualCode} onChange={e=>{setManualCode(e.target.value);invalidate()}} placeholder="เช่น 3.9" /></label><label>สีผังเมือง<select value={manualColor} onChange={e=>{setManualColor(e.target.value);invalidate()}}><option value="">เลือกสีตามข้อมูล DPT</option>{['เหลือง','ส้ม','แดง','ชมพู','ม่วง','ม่วงอ่อน','เขียว','เขียวอ่อน','เขียวมะกอก','เขียวมีกรอบ','เทาอ่อน','เทา','น้ำเงิน','ขาว'].map(c=><option key={c} value={'สี'+c}>{'สี'+c}</option>)}</select></label></div>:mode==='pdf_demo'?<div className="legal-form"><label>ตัวอย่าง PDF จริง<select value={pdfId} onChange={e=>{setPdfId(e.target.value);invalidate()}}>{pdfCases.map(c=><option key={c.case_id} value={c.case_id}>{c.description}</option>)}</select></label></div>:<div className="legal-form"><label>แปลงสมมติ<select value={caseId} onChange={e=>{const c=cases.find(x=>x.case_id===e.target.value);setCaseId(c.case_id);setRoad(c?.facts.road_width_m??'');invalidate()}}>{cases.map(c=><option key={c.case_id} value={c.case_id}>{c.case_id} — {c.scenario}</option>)}</select></label>{fixture&&<div className="legal-small">{fixture.zones.join(' + ')} · {fixture.facts.area_m2.toLocaleString()} ตร.ม. (สมมติ)</div>}</div>}
 {mode!=='demo'&&<DevelopmentInputs facts={summaryFacts} change={(k,v)=>{setSummaryFacts(f=>({...f,[k]:v}));invalidate()}} road={road} setRoad={v=>{setRoad(v);invalidate()}}/>}
 {mode!=='demo'&&<label className="legal-field">วันที่ประเมิน<input type="date" value={analysisDate} onChange={e=>{setAnalysisDate(e.target.value);invalidate()}}/></label>}
 {mode!=='demo'&&<label className="legal-field">พื้นที่กันไว้สำหรับถนน/ระบายน้ำ/ข้อจำกัดอื่น (ตร.ม.) · สมมุติฐานเพื่อคำนวณพื้นที่ขายเท่านั้น<input type="number" min="0" step="1" value={nonpark} onChange={e=>{setNonpark(e.target.value);invalidate()}} placeholder="เว้นว่างหากไม่ทราบ"/></label>}
 {mode==='demo'&&<label className="legal-field">ความกว้างเขตทาง (เมตร)<input type="number" min="0" max="1000" step="0.1" value={road} onChange={e=>{setRoad(e.target.value);invalidate()}} placeholder="ไม่ทราบ"/></label>}
 <button className="legal-run" onClick={run} disabled={busy||(mode==='demo'?!caseId:mode==='actual'?!context.geometry:mode==='manual_review'?(!context.geometry||!manualPlan.trim()||!manualCode.trim()||!manualColor):!pdfCases.length)}>{busy?'กำลังค้น PDF และตรวจเงื่อนไข…':'ประเมินข้อกฎหมาย'}</button>
 {health?.corpus&&<p className="legal-small">คลัง PDF: {health.corpus.pdfs_downloaded} ไฟล์ · อ่านข้อความได้ {health.corpus.indexable} · OCR ต้องตรวจทาน {health.corpus.ocr_required} · ยังตรวจความครบถ้วนไม่เสร็จ · {health.model_requested?'Qwen: '+health.model_requested:'baseline PDF retrieval & rules'}</p>}
 {error&&<p role="alert" className="legal-error">{error}</p>}
 <div aria-live="polite">{result&&<>{result.development_summary&&<DevelopmentSummary key={result.run_id} summary={result.development_summary} runId={result.run_id} isManual={mode==='manual_review'} analysisDate={result.date}/>}<div className="legal-summary"><b>{result.synthetic?'ผลประเมินสมมติ':'ผลตรวจเบื้องต้น'}</b><p>{result.warning}</p>{result.dpt_context&&<div className="legal-kpis"><div><small>สีผังเมือง</small><b>{result.dpt_context.zone_color||'ไม่ทราบ'}</b></div><div><small>หมายเลขบริเวณ</small><b>{result.dpt_context.zone_code||'ไม่ทราบ'}</b></div></div>}{result.estimated_area_m2!=null&&<p>พื้นที่{result.hypothetical_site?'สมมุติ':'ประมาณ'} {result.estimated_area_m2.toLocaleString()} ตร.ม.</p>}<small>Run ID: {result.run_id}</small></div>
 {!result.development_summary&&result.layout_scenario?.status==='illustrative_only'&&<div className="legal-form"><b>พื้นที่ขายเชิงคณิตศาสตร์ (สมมุติฐาน)</b><div className="legal-kpis"><div><small>พื้นที่ขายตัวอย่าง</small><b>{result.layout_scenario.theoretical_saleable_pct}%</b><small>{result.layout_scenario.theoretical_saleable_m2.toLocaleString()} ตร.ม.</small></div><div><small>สวนตามสมมุติฐาน</small><b>{result.layout_scenario.park_m2.toLocaleString()} ตร.ม.</b></div></div><p className="legal-small">{result.layout_scenario.warning}</p><details><summary>หลักฐานและสูตร (A−N)/1.05</summary><Evidence item={result.layout_scenario.evidence}/></details></div>}
 <div className="legal-results">{result.results.map(r=><UseCard item={r} synthetic={result.synthetic} key={r.use}/>)}</div>
 {!!result.alternatives?.length&&<><h3>ทางเลือกจากหลักฐานสมมติ</h3><div className="legal-results">{result.alternatives.map(r=><UseCard item={r} synthetic={true} key={r.use}/>)}</div></>}
 {!!result.missing?.length&&<details><summary>ข้อมูลที่ยังต้องตรวจสอบ</summary><ul className="legal-condition">{result.missing.map((m,i)=><li key={i}>{m}</li>)}</ul></details>}
 <button className="legal-secondary" onClick={saveResult}>บันทึกผล RAG JSON</button>
 <details className="legal-json"><summary>UI–Model API Response (JSON)</summary><pre>{JSON.stringify(result,null,2)}</pre></details></>}</div>
 </div></aside>
}
