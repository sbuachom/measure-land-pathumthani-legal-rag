import React,{useEffect,useRef,useState} from 'react';
import html2canvas from 'html2canvas';
import {jsPDF} from 'jspdf';

const fmt=(v,d=2)=>typeof v==='number'&&Number.isFinite(v)?v.toLocaleString('en-US',{maximumFractionDigits:d}):'ยังไม่ทราบ';
const val=(v,unit)=>v==null?'ยังไม่ทราบ':fmt(v)+(unit?' '+unit:'');
const statuses={residential_candidate:'พบการใช้เพื่ออยู่อาศัย · รอยืนยัน',conditional_candidate:'พบเงื่อนไข · รอยืนยัน',prohibition_candidate:'พบข้อห้ามในฉบับต้นฉบับ',unknown:'ยังสรุปไม่ได้'};
const roadStatuses={unknown:'ยังไม่มีหลักฐานเพียงพอ',missing_width:'ต้องระบุความกว้างเขตทางจริง',below_original_screen:'ต่ำกว่าเกณฑ์คัดกรองฉบับ 2552 · ต้องตรวจข้อยกเว้น',meets_original_width_only:'ไม่ต่ำกว่าเกณฑ์คัดกรองฉบับ 2552 · ยังต้องตรวจเงื่อนไขอื่น'};
const lotStatuses={unknown:'ข้อมูลขนาดแปลงย่อยยังไม่ครบ',below_original_screen:'ต่ำกว่าเกณฑ์คัดกรองฉบับ 2552',meets_original_size_only:'เข้าเกณฑ์ขนาดเบื้องต้น · ยังไม่ใช่การอนุญาต',review_detached_dimension_exception:'ต้องตรวจเงื่อนไขแปลง 60 ตร.ว. ในข้อ 9.1'};
const railMethods={straight_line:'ระยะเส้นตรง',travel_route:'ระยะตามเส้นทาง',document:'ข้อมูลจากเอกสาร'};
const denom={entire_zone:'พื้นที่ทั้งบริเวณผัง',permit_parcel:'แปลงที่ยื่นขออนุญาต',whole_subdivision_project:'พื้นที่โครงการทั้งหมด',saleable_area:'พื้นที่ขาย',unknown:'ไม่ทราบฐาน'};
function Citation({e}){return e?<a className="ds-cite" href={e.local_pdf} target="_blank" rel="noreferrer">{e.document} {e.clause?'ข้อ '+e.clause+' · ':''}PDF หน้า {e.page}</a>:null}

export const initialSummaryFacts={housing_type:'detached',road_name:'',road_source:'',station_name:'',rail_distance_m:'',rail_distance_method:'',frontage_m:'',plot_area_wa:'',plot_width_m:'',plot_depth_m:''};
export function packSummaryFacts(f){
 const numbers=new Set(['rail_distance_m','frontage_m','plot_area_wa','plot_width_m','plot_depth_m']);
 return Object.fromEntries(Object.entries(f).filter(([,v])=>v!=='').map(([k,v])=>[k,numbers.has(k)?Number(v):v]))
}
export function DevelopmentInputs({facts,change,road,setRoad}){
 const input=(key,label,placeholder,number=false)=> <label>{label}<input value={facts[key]} type={number?'number':'text'} min={number?'0':undefined} step={number?'0.01':undefined} maxLength={number?undefined:200} placeholder={placeholder} onChange={e=>change(key,e.target.value)}/></label>;
 return <section className="legal-form ds-inputs">
 <h3>รายละเอียดแปลงและสมมติฐานจัดสรร</h3>
 <p className="legal-small">กรอกเฉพาะข้อมูลที่ทราบจริงจากการวัดหรือเอกสาร ส่วนขนาดแปลงย่อยและพื้นที่กันไว้เป็นสมมติฐานในการออกแบบ</p>
 <div className="ds-input-grid">
 {input('road_name','ชื่อถนนหน้าแปลง','เช่น ชื่อถนนตามแผนที่')}
 <label>ความกว้างเขตทาง (ม.)<input type="number" min="0" max="1000" step=".01" value={road} onChange={e=>setRoad(e.target.value)} placeholder="เขตทาง ไม่ใช่ผิวจราจร"/></label>
 {input('road_source','แหล่งข้อมูลถนน/เขตทาง','เลขเอกสาร หรือวิธีวัด')}
 {input('frontage_m','หน้ากว้างแปลงติดถนน (ม.)','จากการวัดแนวเขต',true)}
 {input('station_name','ชื่อสถานีรถไฟฟ้า','ชื่อสถานีที่ตรวจสอบ')}
 {input('rail_distance_m','ระยะถึงสถานี (ม.)','ไม่ทราบให้เว้นว่าง',true)}
 <label>วิธีวัดระยะถึงสถานี<select value={facts.rail_distance_method} onChange={e=>change('rail_distance_method',e.target.value)}><option value="">ไม่ทราบ</option>{Object.entries(railMethods).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
 <label>ประเภทที่ต้องการประเมิน<select value={facts.housing_type} onChange={e=>change('housing_type',e.target.value)}><option value="detached">บ้านเดี่ยวจัดสรร</option><option value="semi_detached">บ้านแฝดจัดสรร</option><option value="townhouse">บ้านแถวจัดสรร</option></select></label>
 {input('plot_area_wa','ขนาดแปลงย่อยที่วางแผน (ตร.ว.)','สมมติฐาน',true)}
 {input('plot_width_m','หน้ากว้างแปลงย่อย (ม.)','สมมติฐาน',true)}
 {input('plot_depth_m','ความลึกแปลงย่อย (ม.)','สมมติฐาน',true)}
 </div>
 </section>
}
function ParcelShape({geometry}){
 const ref=useRef(null);
 useEffect(()=>{
  if(!geometry||!ref.current)return;
  const canvas=ref.current,c=canvas.getContext('2d'),W=canvas.width,H=canvas.height;
  const raw=geometry.geometry.coordinates[0],r=geometry.center.lat*Math.PI/180;
  const p=raw.map(([x,y])=>[x*Math.cos(r),-y]);
  const xs=p.map(q=>q[0]),ys=p.map(q=>q[1]),x0=Math.min(...xs),y0=Math.min(...ys),dx=Math.max(...xs)-x0,dy=Math.max(...ys)-y0,scale=Math.min((W-96)/(dx||1),(H-88)/(dy||1));
  const pts=p.map(([x,y])=>[(W-dx*scale)/2+(x-x0)*scale,(H-dy*scale)/2+(y-y0)*scale]);
  c.clearRect(0,0,W,H);c.fillStyle='#edf3f6';c.fillRect(0,0,W,H);
  c.strokeStyle='#d7e2e9';c.lineWidth=1;for(let i=20;i<W;i+=30){c.beginPath();c.moveTo(i,0);c.lineTo(i,H);c.stroke()}for(let i=20;i<H;i+=30){c.beginPath();c.moveTo(0,i);c.lineTo(W,i);c.stroke()}
  c.beginPath();pts.forEach(([x,y],i)=>i===0?c.moveTo(x,y):c.lineTo(x,y));c.closePath();c.fillStyle='#d8b66388';c.fill();c.strokeStyle='#a27a26';c.lineWidth=3;c.stroke();
  c.font='bold 12px sans-serif';c.textAlign='center';c.textBaseline='middle';if(pts.length<=13)geometry.edge_lengths_m.forEach((n,i)=>{const a=pts[i],b=pts[i+1],x=(a[0]+b[0])/2,y=(a[1]+b[1])/2,text=fmt(n,1)+' m',w=c.measureText(text).width+12;c.fillStyle='#fff';c.fillRect(x-w/2,y-10,w,20);c.fillStyle='#163659';c.fillText(text,x,y)});
  c.fillStyle='#163659';c.font='bold 13px sans-serif';c.fillText('N ↑',W-28,20)
 },[geometry]);
 return <canvas ref={ref} width={520} height={300} className="ds-parcel" aria-label="แผนภาพขอบเขตแปลงตามพิกัดจริง"/>
}
function Section({title,children}){return <section className="ds-section" data-report-block><h3>{title}</h3><div className="ds-section-body">{children}</div></section>}
const Pair=({label,children})=><><dt>{label}</dt><dd>{children}</dd></>;
const Metric=({label,value,note})=><div className="ds-metric"><small>{label}</small><strong>{value}</strong>{note&&<span>{note}</span>}</div>;

export default function DevelopmentSummary({summary,runId,isManual,analysisDate}){
 const ref=useRef(null),[exporting,setExporting]=useState(false),[exportError,setExportError]=useState(''),[mapImage,setMapImage]=useState(''),[mapBusy,setMapBusy]=useState(false);
 const {site,zoning,legal_metrics:m,scenario,road_check:road,lot_check:lot}=summary,g=site.geometry,t=site.thai_area;
 const overlay=summary.zoning_overlay;
 const source=site.hypothetical?'แปลงตัวอย่างสมมติ · PDF จริง':isManual?'ผังที่กรอกเองยังไม่ยืนยัน':overlay?overlay.unverified_import?'GIS นำเข้า · ยังไม่ยืนยัน':'GIS ตามชุดข้อมูลอ้างอิง':zoning?zoning.source_transport==='client_browser'?'DPT ผ่าน Chrome ผู้ใช้ · ไม่ได้ยืนยันฝั่งเซิร์ฟเวอร์ · จุดเดียว':'DPT จุดเดียว · ยังไม่ยืนยันทั้งแปลง':'ยังไม่ได้ยืนยันผังเมือง';
 const candidate=summary.screening_status,blocked=candidate==='prohibition_candidate';
 useEffect(()=>{setMapImage('');setExportError('');ref.current?.scrollIntoView({block:'start',behavior:'smooth'})},[runId]);
 async function capture(){
  setMapBusy(true);setExportError('');const start=window.getLandMeasureLegalContext?.();
  try{const image=await window.captureLandMapForSummary?.();const end=window.getLandMeasureLegalContext?.();if(!image||!start||start.revision!==end?.revision)throw Error('แผนที่เปลี่ยนระหว่างจับภาพ');setMapImage(image)}catch(e){setExportError('จับภาพแผนที่ไม่ได้ ใช้ภาพขอบเขตแทน: '+e.message)}finally{setMapBusy(false)}
 }
 async function savePdf(){
  setExporting(true);setExportError('');
  try{
   await document.fonts.ready;
   const pdf=new jsPDF({orientation:'portrait',unit:'mm',format:'a4',compress:true}),margin=10,usableW=190,usableH=272;
   let y=margin;
   for(const block of ref.current.querySelectorAll('[data-report-block]')){
    const canvas=await html2canvas(block,{scale:2,backgroundColor:'#ffffff',useCORS:true,logging:false,windowWidth:Math.max(1000,document.documentElement.clientWidth)});
    if(!canvas.width||!canvas.height)continue;
    let w=usableW,h=canvas.height/canvas.width*w;
    if(h>usableH){w*=usableH/h;h=usableH}
    if(y+h>297-margin-5){pdf.addPage();y=margin}
    const x=margin+(usableW-w)/2;
    pdf.addImage(canvas.toDataURL('image/jpeg',0.94),'JPEG',x,y,w,h);
    // Keep source links clickable even though the Thai report is rasterized.
    const box=block.getBoundingClientRect();
    for(const anchor of block.querySelectorAll('a[href]')){
      const b=anchor.getBoundingClientRect();
      if(box.width&&box.height&&b.width&&b.height)pdf.link(x+(b.left-box.left)*w/box.width,y+(b.top-box.top)*h/box.height,b.width*w/box.width,b.height*h/box.height,{url:anchor.href});
    }
    y+=h+4;
   }
   const n=pdf.getNumberOfPages();for(let i=1;i<=n;i++){pdf.setPage(i);pdf.setFontSize(8);pdf.text('Measure Land | '+runId.slice(0,8)+' | '+i+'/'+n,10,291)}
   pdf.save('Development_Summary_'+runId.slice(0,8)+'.pdf')
  }catch(e){setExportError('ส่งออก PDF ไม่สำเร็จ: '+e.message)}finally{setExporting(false)}
 }
 return <div className="ds-wrap">
 <div className="ds-actions"><button className="legal-secondary" disabled={exporting||mapBusy} onClick={savePdf}>{exporting?'กำลังสร้าง PDF…':'Export Summary PDF'}</button>{g&&window.captureLandMapForSummary&&<button className="legal-secondary" disabled={mapBusy||exporting} onClick={capture}>{mapBusy?'กำลังจับภาพ…':'เพิ่มภาพแผนที่จริง'}</button>}</div>
 {exportError&&<p role="alert" className="legal-error">{exportError}</p>}
 <div ref={ref} className="ds-report">
 <header className="ds-title" data-report-block><span>MEASURE LAND / DEVELOPMENT SCREENING</span><h2>สรุปศักยภาพพัฒนาที่ดิน</h2><p>{source} · {analysisDate}</p><div className="ds-alert">ผลตรวจเบื้องต้น ไม่ใช่หนังสือรับรองการจัดสรรหรือใบอนุญาต</div></header>
 <Section title="1  ข้อมูลตั้งต้น">
 <div className="ds-site-grid"><div className="ds-map">{g?(mapImage?<img src={mapImage} alt="ภาพแผนที่ของแปลงที่ประเมิน"/>:<ParcelShape geometry={g}/>):<div className="ds-no-map">โหมดตัวอย่าง: ไม่มีขอบเขตแปลงจริง</div>}<small>{mapImage?'ภาพจากแผนที่ที่วาด ไม่ใช่ภาพรังวัด':g?'แผนภาพแนวเขตจาก Polygon · ไม่ใช่ภาพถ่ายหรือหลักฐานรังวัด':'ไม่มีพิกัดจริงในกรณีตัวอย่าง'}</small></div>
 <dl className="ds-facts">
 <Pair label="พิกัดกึ่งกลาง">{g?g.center.lat.toFixed(6)+', '+g.center.lng.toFixed(6):'ไม่ระบุ'}</Pair>
 <Pair label="ขนาดที่ดิน">{t.rai} ไร่ {t.ngan} งาน {fmt(t.sq_wa)} ตร.ว.</Pair>
 <Pair label="พื้นที่">{val(site.area_m2,'ตร.ม.')}{!site.hypothetical&&<small>ประมาณจากขอบเขต Polygon</small>}</Pair>
 <Pair label="รูปแปลงโดยประมาณ">{g?val(g.extent_ew_m,'ม.')+' ตะวันออก–ตะวันตก × '+val(g.extent_ns_m,'ม.')+' เหนือ–ใต้':'ไม่ระบุ'}</Pair>
 <Pair label="หน้ากว้างติดถนน">{val(site.frontage_m,'ม.')}<small>ข้อมูลผู้กรอก ไม่ใช่ความกว้างเขตทาง</small></Pair>
 <Pair label="ผังเมือง">{zoning?.landuse_image_data_url?.startsWith('data:image/png;base64,')&&<img src={zoning.landuse_image_data_url} alt="สัญลักษณ์ผังสีจาก DPT" style={{width:36,height:36,objectFit:'contain',verticalAlign:'middle',marginRight:8}}/>}{overlay?.zones?.length?overlay.zones.map((z,i)=><div key={i}>{z.zone_color} · {z.zone_code} <small>ทับซ้อน {fmt(z.share_pct)}%</small></div>):zoning?zoning.zone_color+' · '+zoning.zone_code:'ยังไม่ยืนยันสีและหมายเลข'}{zoning&&<small>{zoning.routing?.plan_name||zoning.plan_name||zoning.routing?.plan_id||''}</small>}<small>{source}{overlay?' · ครอบคลุม '+fmt(overlay.coverage_pct)+'% · '+overlay.source_label:''}</small></Pair>
 <Pair label="ถนนหน้าแปลง">{site.road_name||'ยังไม่ทราบ'}</Pair>
 <Pair label="ความกว้างเขตทาง">{val(site.road_width_m,'ม.')}<small>{site.road_source||'ยังไม่มีเอกสารยืนยัน'} · ผู้กรอก</small></Pair>
 <Pair label="ระยะจากรถไฟฟ้า">{site.station_name||'ยังไม่ทราบ'}{site.rail_distance_m!=null&&<small>{val(site.rail_distance_m,'ม.')} · {railMethods[site.rail_distance_method]} · ผู้กรอก</small>}</Pair>
 </dl></div></Section>
 <Section title="2  ศักยภาพตามผังเมืองและกฎหมาย">
 <div className="ds-metrics">{[['FAR',m.far,''],['OSR',m.osr_pct,'%'],['Max GFA',m.max_gfa_m2,'ตร.ม.'],['Bonus FAR',m.bonus_far_pct,'%'],['Total GFA',m.total_gfa_m2,'ตร.ม.']].map(([n,v,u])=><Metric key={n} label={n} value={v==null?'—':val(v,u)} note={v==null?'ยังไม่ยืนยัน':''}/>)}</div>
 <p className="ds-note">{summary.legal_metric_reason} · ไม่ใช้ตัวเลขจากภาพตัวอย่าง</p>{summary.metric_evidence?.map(e=><Citation key={e.id} e={e}/>)}
 <div className="ds-metrics two"><Metric label="สัดส่วนที่กฎหมายอนุญาตของแปลง" value={m.legal_developable_pct==null?'ยังสรุปไม่ได้':val(m.legal_developable_pct,'%')}/><Metric label="จำนวนบ้านสูงสุดตามกฎหมาย" value={m.legal_max_units==null?'ยังสรุปไม่ได้':val(m.legal_max_units,'หลัง')}/></div>
 <ul className="ds-list">{summary.percentages.map((p,i)=><li key={i}><b>{p.value}%</b> {p.applies_to} <small>ฐาน: {denom[p.denominator]||p.denominator}</small><Citation e={p.evidence}/></li>)}</ul>
 </Section>
 <Section title="3  ข้อสรุปเชิงพัฒนา">
 <div className="ds-choice"><div><small>ประเภทที่ต้องการพัฒนา (ไม่ใช่ข้อยืนยัน Best Use)</small><h4>{summary.selected_use_label}จัดสรร</h4></div><span className={'legal-status '+candidate}>{statuses[candidate]||statuses.unknown}</span></div>
 <p>{summary.reason}</p>
 <div className="ds-alternatives">{summary.housing_options.map(o=><div key={o.use}><b>{o.label}</b><small>{statuses[o.screening_status]||statuses.unknown}</small></div>)}</div>
 <div className="ds-metrics two"><Metric label="พื้นที่ขายตามสมมติฐาน" value={scenario.saleable_m2==null?'—':val(scenario.saleable_m2,'ตร.ม.')} note={scenario.saleable_pct==null?'ยังไม่มีผล':val(scenario.saleable_pct,'% ของแปลง')}/><Metric label="จำนวนบ้านเชิงพื้นที่ (ไม่ใช่จำนวนอนุญาต)" value={scenario.units==null?'—':val(scenario.units,'หลัง')} note={scenario.unit_area_m2==null?'ต้องระบุขนาดแปลงย่อย':val(scenario.unit_area_m2/4,'ตร.ว./แปลง')}/></div>
 {scenario.status==='illustrative_only'?<><p className="ds-note">หักถนน/ระบายน้ำ/ข้อจำกัดอื่น {val(scenario.nonpark_m2,'ตร.ม.')} · กันสวน {val(scenario.park_m2,'ตร.ม.')} · สูตร {scenario.formula} จากตัวบทฉบับ 2552 และสมมติฐานผู้ใช้ ไม่ใช่เพดานพื้นที่ขายทางกฎหมาย</p><Citation e={scenario.evidence}/></>:<p className="ds-note">{blocked?'ระงับการแสดงศักยภาพขาย เพราะพบข้อห้ามในฉบับต้นฉบับ':'กรอกพื้นที่กันไว้เพื่อคำนวณตัวอย่างพื้นที่ขาย'}</p>}
 </Section>
 <Section title="4  เงื่อนไขสำคัญ / Key Takeaways">
 <ul className="ds-list"><li><b>ถนนเข้าออกโครงการ:</b> {roadStatuses[road.status]}{road.required_width_m!=null&&<small>เกณฑ์คัดกรองจากขนาดโครงการและจำนวนแปลงที่สมมติ (ใช้ระดับเข้มกว่า): เขตทาง {val(road.required_width_m,'ม.')} · ผิวจราจร {val(road.required_carriageway_m,'ม.')} · ต้องตรวจภาระจำยอมและเงื่อนไขตามข้อ 18</small>}{road.evidence.map(e=><Citation key={e.id} e={e}/>)}</li>
 <li><b>แปลงย่อย:</b> {lotStatuses[lot.status]}{lot.minimum_area_wa!=null&&<small>เกณฑ์ฉบับ 2552: {val(lot.minimum_area_wa,'ตร.ว.')} · มิติขั้นต่ำ {val(lot.minimum_dimension_m,'ม.')}{lot.alternate_area_wa?' · กรณีมิติไม่ถึงต้องตรวจเกณฑ์ '+lot.alternate_area_wa+' ตร.ว.':''}</small>}<Citation e={lot.evidence}/></li>
 <li>ต้องยืนยันขอบเขตทั้งแปลง ฉบับกฎหมายล่าสุด สิทธิทางเข้าออก และผังสาธารณูปโภคก่อนสรุปสิทธิพัฒนา</li></ul>
 </Section>
 {summary.conditions.map((c,i)=><div className="ds-condition" key={i} data-report-block><b>{c.text}</b><Citation e={c.evidence}/></div>)}
 {summary.missing.length>0&&<Section title="ข้อมูลที่ยังต้องตรวจสอบ"><ul className="ds-list">{summary.missing.map((x,i)=><li key={i}>{x}</li>)}</ul></Section>}
 </div></div>
}
