"""Boundary between Measure Land and Legal RAG. Real and demo are isolated."""
import math,json,hashlib,re
from datetime import date
from pathlib import Path
from collections import Counter
from uuid import uuid4
from .engine import LegalEngine, USES, grams
import os
from .development_summary import polygon_area, validate_facts, build_summary

ROOT=Path(__file__).resolve().parents[1]
CASES={c['case_id']:c for c in json.loads((ROOT/'data/parcels.demo.json').read_text(encoding='utf8'))}
ENGINE=LegalEngine(model=os.environ.get('OLLAMA_MODEL'))
DPT_SOURCE='https://landuseplan.dpt.go.th/map/'

def validate_polygon(raw):
    """Validate a closed, simple GeoJSON Polygon, coordinate order lon/lat.
    This demo contract supports one exterior ring only. No topology/overlay claim."""
    if not isinstance(raw,dict) or raw.get('type')!='Polygon':
        raise ValueError('geometry must be a GeoJSON Polygon')
    coords=raw.get('coordinates')
    if not isinstance(coords,list) or len(coords)!=1 or not isinstance(coords[0],list):
        raise ValueError('exactly one exterior ring required')
    ring=coords[0]
    if not 4<=len(ring)<=201: raise ValueError('polygon needs 3–200 vertices plus closure')
    pts=[]
    for p in ring:
        if (not isinstance(p,list) or len(p)!=2 or any(type(x) not in (int,float) or not math.isfinite(x) for x in p)
            or not -180<=p[0]<=180 or not -90<=p[1]<=90):
            raise ValueError('invalid longitude/latitude')
        pts.append(tuple(float(x) for x in p))
    if pts[0]!=pts[-1]: raise ValueError('polygon is not closed')
    p=pts[:-1]
    if len(set(p))!=len(p): raise ValueError('duplicate vertices')
    if max(x for x,y in p)-min(x for x,y in p)>1 or max(y for x,y in p)-min(y for x,y in p)>1:
        raise ValueError('polygon span exceeds local parcel scope')
    # Local coordinate translation improves numerical stability.
    origin=p[0]; v=[(x-origin[0],y-origin[1]) for x,y in p]
    n=len(v)
    def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def on(a,b,c):return abs(cross(a,b,c))<=1e-16 and min(a[0],b[0])-1e-12<=c[0]<=max(a[0],b[0])+1e-12 and min(a[1],b[1])-1e-12<=c[1]<=max(a[1],b[1])+1e-12
    def intersect(a,b,c,d):
        x,y,z,w=cross(a,b,c),cross(a,b,d),cross(c,d,a),cross(c,d,b)
        return (x*y<0 and z*w<0) or on(a,b,c) or on(a,b,d) or on(c,d,a) or on(c,d,b)
    for i in range(n):
        a,b=v[i],v[(i+1)%n]
        prev=v[(i-1)%n]
        if abs(cross(prev,a,b))<=1e-16 and (on(prev,a,b) or on(a,b,prev)):
            raise ValueError('polygon backtracks/overlapping adjacent edges')
        for j in range(i+2,n):
            if i==0 and j==n-1: continue
            if intersect(a,b,v[j],v[(j+1)%n]): raise ValueError('polygon self-intersects')
    area=polygon_area(pts)
    if area<0.01:raise ValueError('polygon area too small')
    canonical={'type':'Polygon','coordinates':[[list(x) for x in pts]]}
    canonical_json=json.dumps(canonical,separators=(',',':'),sort_keys=True)
    return canonical,hashlib.sha256(canonical_json.encode()).hexdigest(),round(area,2)

def road_fact(value):
    if value is None:return None
    if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1000:
        raise ValueError('road_width_m must be 0–1000 or null')
    return value

def demo_assess(body,engine=ENGINE):
    if not isinstance(body,dict) or set(body)-{'mode','case_id','road_width_m'}:raise ValueError('invalid demo fields')
    caseid=body.get('case_id')
    if not isinstance(caseid,str) or caseid not in CASES:raise ValueError('unknown synthetic case')
    case={k:v for k,v in CASES[caseid].items() if k!='expected'}
    case['facts']=dict(case['facts'])
    if 'road_width_m' in body:case['facts']['road_width_m']=road_fact(body['road_width_m'])
    result=engine.assess(case)
    return result|{'run_id':str(uuid4()),'input':case,'gis_source':'DEMO fixture — no actual zoning overlay'}

def point_in_polygon(point,geometry):
    """Ray casting: treat boundary as inside, exclude a centroid outside concave parcel."""
    if not isinstance(point,dict):return False
    x,y=point.get('lng'),point.get('lat')
    if not isinstance(x,(int,float)) or not isinstance(y,(int,float)):return False
    ring=geometry['coordinates'][0]
    inside=False
    for (a,b),(c,d) in zip(ring,ring[1:]):
        if abs((c-a)*(y-b)-(d-b)*(x-a))<=1e-14 and min(a,c)-1e-10<=x<=max(a,c)+1e-10 and min(b,d)-1e-10<=y<=max(b,d)+1e-10:return True
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a:inside=not inside
    return inside

from .pdf_rag import evaluate_pdf, corpus_health, MANIFEST
from .zoning import zoning_identity, explicit_color, normalize_code

def point_context(job,job_input,polygon_hash,geometry):
    """Exact point/geometry linkage; browser transport is explicitly unverified."""
    if not job_input or job_input.get('geometry_hash')!=polygon_hash or not point_in_polygon(job_input.get('point'),geometry):return None
    if not job or job.get('status')!='done' or job.get('error'):return None
    result=job.get('result') or {}
    if result.get('provider')!='dpt' or result.get('case') not in ('CASE_1_DPT','CASE_1_DPT_CLIENT') or not result.get('found'):return None
    client=result.get('case')=='CASE_1_DPT_CLIENT'
    if client != (job_input.get('transport')=='client_browser'):return None
    dpt=result.get('dpt') or {}
    if not dpt.get('zone_code') or not dpt.get('zone_color') or dpt.get('routing',{}).get('legend_conflict'):return None
    ctx={'zone_color':dpt['zone_color'],'zone_code':dpt['zone_code'],'routing':dpt.get('routing',{}),'source':DPT_SOURCE,'point':job_input.get('point')}
    if client:
        ctx.update(source_transport='client_browser',server_verified=False)
    image=dpt.get('landuse_image_data_url')
    if isinstance(image,str) and image.startswith('data:image/png;base64,') and len(image)<=512*1024:
        ctx['landuse_image_data_url']=image
    return ctx

PDF_CASES={
    'province-pink':{'plan':'ผังเมืองรวมจังหวัดปทุมธานี พ.ศ. 2558','code':'1.1','area_m2':16000,'description':'สีชมพู · ตัวอย่างผังจังหวัด'},
    'province-purple':{'plan':'ผังเมืองรวมจังหวัดปทุมธานี พ.ศ. 2558','code':'2.1','area_m2':16000,'description':'สีม่วง · ตัวอย่างข้อห้าม'},
    'lamlukka-green':{'plan':'ผังเมืองรวมเมืองลำลูกกา - บึงยี่โถ จังหวัดปทุมธานี พ.ศ. 2555','code':'6.30','area_m2':16000,'description':'สีเขียว 6.30 · ข้อห้ามเฉพาะบริเวณ'},
    'nongsuea-green':{'plan':'ผังเมืองรวมเมืองหนองเสือ - คลองหลวง - ธัญบุรี จังหวัดปทุมธานี พ.ศ. 2550','code':'5.1','area_m2':16000,'description':'สีเขียว · เงื่อนไขบ้านแถว 5% และที่ว่าง'},
    'tkl-new-red':{'plan':'ผังเมืองรวมเมืองท่าโขลง - คลองหลวง - รังสิต จังหวัดปทุมธานี พ.ศ. 2568','code':'3.15','color':'สีแดง','area_m2':16000,'description':'สีแดง 3.15 · แก้ไขปี 2568 (จำลอง)'},
    'tkl-gap':{'plan':'ผังเมืองรวมเมืองท่าโขลง - คลองหลวง - รังสิต จังหวัดปทุมธานี พ.ศ. 2552','code':'1.9','color':'สีเหลือง','area_m2':16000,'description':'ผังท่าโขลง · กรณี PDF หลักยังขาด'}
}

def result_rows(ctx,as_of):
    results=[]
    for u in list(USES)[:3]:
        row=evaluate_pdf(ctx,u,as_of)
        results.append({'use':u,'label':USES[u],'status':'needs_info',
                        'parcel_legal_developable_pct':None,'saleable_pct':None,
                        **row})
    return results

def layout_scenario(total_m2,nonpark_m2,as_of):
    """Illustrative area budget only. Not a zoning clearance or legal saleable cap.
    Assume 5% of saleable area as park per original PT 2552 clause 34,
    and disjoint nonpark deductions. S + .05*S + N <= A.
    """
    if nonpark_m2 is None:return None
    if type(nonpark_m2) not in (int,float) or not math.isfinite(nonpark_m2) or not 0<=nonpark_m2<=total_m2:
        raise ValueError('layout_nonpark_m2 must be between 0 and parcel area')
    from .pdf_rag import match_evidence
    ev=match_evidence('PT_SUBDIVISION_2552',34,'คำนวณจากพื้นที่จัดจำหน่าย ไม่น้อยกว่าร้อยละ 5')
    if not ev or str(as_of)<'2009-04-27':return {'status':'no_verified_source'}
    saleable=(total_m2-nonpark_m2)/1.05
    return {'status':'illustrative_only','gross_area_m2':total_m2,'nonpark_m2':nonpark_m2,'assumed_park_ratio_on_saleable':0.05,'theoretical_saleable_m2':round(saleable,2),'theoretical_saleable_pct':round(saleable/total_m2*100,2),'park_m2':round(saleable*.05,2),'formula':'(A-N)/1.05','warning':'ตัวอย่างคำนวณจากสมมุติฐานพื้นที่ถนน/ระบายน้ำ/ข้อจำกัดอื่นที่ไม่ซ้ำกัน และเกณฑ์สวนจาก PDF 2552 เท่านั้น ไม่ใช่ % ที่กฎหมายอนุญาต ไม่รวมเงื่อนไขรูปแปลง/โควตา/ฉบับปัจจุบัน', 'evidence':ev}

def actual_assess(body,jobs,job_inputs):
    if not isinstance(body,dict) or set(body)-{'mode','geometry','dpt_job_id','road_width_m','analysis_date','layout_nonpark_m2','summary_facts'}:raise ValueError('invalid actual fields')
    geom,h,area=validate_polygon(body.get('geometry'))
    d=body.get('analysis_date',str(date.today()))
    if not isinstance(d,str):raise ValueError('invalid analysis_date')
    as_of=date.fromisoformat(d)
    fact=road_fact(body.get('road_width_m'))
    jobid=body.get('dpt_job_id')
    if jobid is not None and not isinstance(jobid,str):raise ValueError('invalid dpt_job_id')
    ctx=point_context(jobs.get(jobid),job_inputs.get(jobid),h,geom)
    return {'run_id':str(uuid4()),'synthetic':False,'mode':'actual_pdf_rag','date':str(as_of),
      'warning':('ผลตรวจจาก DPT ผ่าน Chrome ผู้ใช้ ไม่ได้ยืนยันฝั่งเซิร์ฟเวอร์ · ' if ctx and ctx.get('source_transport')=='client_browser' else '')+'ผลตรวจตัวบทเบื้องต้น ไม่ใช่ใบอนุญาต: ผังจาก DPT เป็นจุดเดียว ไม่ใช่ overlay ทั้งแปลง และยังตรวจฉบับปัจจุบัน/ข้อยกเว้นไม่ครบ',
      'geometry_hash':h,'estimated_area_m2':area,'area_method':'spherical Turf-compatible approximate; not cadastral area',
      'input':{'geometry':geom,'facts':{'road_width_m':fact}},
      'dpt_context':ctx,'corpus':corpus_health(),'missing':MANIFEST['unresolved']+['GIS overlay ทั้งแปลง','จำนวนแปลงย่อย เขตทาง รูปแปลง จุดระบายน้ำ และข้อจำกัดเฉพาะพื้นที่'],
      'results':result_rows(ctx,as_of),'layout_scenario':layout_scenario(area,body.get('layout_nonpark_m2'),as_of),'alternatives':[]}

def pdf_demo(body):
    if set(body)-{'mode','case_id','analysis_date','road_width_m','layout_nonpark_m2','summary_facts'}:raise ValueError('invalid PDF demo fields')
    case=PDF_CASES.get(body.get('case_id'))
    if not case:raise ValueError('unknown PDF demo case')
    as_of=date.fromisoformat(body.get('analysis_date') or '2026-12-18')
    ctx=zoning_identity(case['plan'],case['code'],case.get('color'))
    rows=result_rows(ctx,as_of)
    for row in rows:
        for pct in row['percentages']:
            if pct['denominator']=='whole_subdivision_project':
                pct['hypothetical_area_m2']=case['area_m2']*pct['value']/100
    return {'mode':'pdf_demo','run_id':str(uuid4()),'synthetic':False,'hypothetical_site':True,
      'date':str(as_of),'warning':'สมมุติสีและบริเวณของโครงการ 10 ไร่เพื่อทดสอบระบบ PDF จริง ไม่ได้ตรวจตำแหน่งจริงหรือยืนยันกฎหมายล่าสุด',
      'estimated_area_m2':case['area_m2'],'dpt_context':ctx,'corpus':corpus_health(),
      'results':rows,'layout_scenario':layout_scenario(case['area_m2'],body.get('layout_nonpark_m2',4000),as_of),'alternatives':[],'missing':MANIFEST['unresolved']}

def manual_review(body):
    """User-entered zoning, never treated as a verified DPT result."""
    if set(body)-{'mode','geometry','plan_name','zone_code','zone_color','analysis_date','layout_nonpark_m2','road_width_m','summary_facts'}:
        raise ValueError('invalid manual review fields')
    geom,h,area=validate_polygon(body.get('geometry'))
    plan,code,color=(body.get(k) for k in ('plan_name','zone_code','zone_color'))
    if not all(isinstance(v,str) and 0<len(v.strip())<=200 for v in (plan,code,color)):
        raise ValueError('กรุณากรอกชื่อผัง หมายเลข และสี')
    if not normalize_code(code) or not explicit_color(color):
        raise ValueError('หมายเลขหรือสีไม่ถูกต้อง')
    as_of=date.fromisoformat(body.get('analysis_date') or str(date.today()))
    ctx=zoning_identity(plan,code,color)
    ctx['routing']['color_source']='user_entered_unverified'
    ctx['source']='manual_unverified'
    return {'run_id':str(uuid4()),'synthetic':False,'mode':'manual_review','date':str(as_of),
            'warning':'ข้อมูลผังที่ผู้ใช้กรอกเอง ยังไม่ได้ยืนยันกับ DPT หรือพื้นที่จริง ไม่ใช่ผลอนุญาต',
            'estimated_area_m2':area,'geometry_hash':h,'dpt_context':ctx,
            'corpus':corpus_health(),'missing':MANIFEST['unresolved']+['ยืนยันสีและตำแหน่งกับ DPT และ overlay ทั้งแปลง'],
            'results':result_rows(ctx,as_of),'layout_scenario':layout_scenario(area,body.get('layout_nonpark_m2'),as_of),'alternatives':[]}


def gis_assess(body):
    """Recompute reference/demo or use server-owned, parcel-bound import result.
    Only a complete, unambiguous single zone can route the whole parcel to PDF
    RAG. Every unambiguous zone is separately screened for multi/partial cases.
    """
    from .gis import lookup, imported_result
    mode=body['mode']
    common={'mode','road_width_m','analysis_date','layout_nonpark_m2','summary_facts'}
    extra={'gis':{'geometry'},'gis_demo':{'gis_demo_case'},'gis_import':{'geometry','lookup_id'}}[mode]
    if set(body)-(common|extra):
        raise ValueError('invalid GIS assessment fields')
    as_of=date.fromisoformat(body.get('analysis_date') or str(date.today()))
    facts=validate_facts(body.get('summary_facts'))
    road=road_fact(body.get('road_width_m'))
    if mode=='gis_demo':
        overlay=lookup('demo',demo_case=body.get('gis_demo_case','multi'))
    elif mode=='gis':
        overlay=lookup('actual',geometry=body.get('geometry'))
        if overlay['dataset']['data_date']>str(as_of):
            raise ValueError('วันที่ประเมินก่อนวันที่ชุดข้อมูล GIS ต้องใช้ชั้นข้อมูลที่ตรงช่วงเวลา')
    else:
        _,fingerprint,_=validate_polygon(body.get('geometry'))
        overlay=imported_result(body.get('lookup_id'),fingerprint)
    geom=overlay['parcel_geometry']
    area=overlay['parcel_area_m2']
    # Preserve distinction between a genuine PDF corpus and hypothetical zoning.
    # Never run synthetic legal fixture logic for real PDFs.
    def context(z):
        return {k:z[k] for k in ('zone_color','zone_code','routing','source')}
    if len(overlay['zones'])>12:raise ValueError('พบมากกว่า 12 โซน กรุณาแบ่งพื้นที่เพื่อประเมินทีละส่วน')
    per_zone=[{'zone':context(z),'area_m2':z['area_m2'],'share_pct':z['share_pct'],
               'results':result_rows(context(z),as_of)} for z in overlay['zones']]
    single=overlay['status']=='single_zone' and len(per_zone)==1
    ctx=per_zone[0]['zone'] if single else None
    rows=per_zone[0]['results'] if single else result_rows(None,as_of)
    if not single:
        for row in rows:
            row['reason']='ไม่สรุปทั้งแปลงเมื่อมีหลายบริเวณ พื้นที่ไม่ครอบคลุม หรือข้อขัดแย้งของ GIS กรุณาดูหลักฐานแยกโซน'
    warning={
        'gis':'GIS อ้างอิงตามรุ่นข้อมูลที่ผู้ดูแลนำเข้า ยังต้องยืนยันผังที่บังคับใช้และข้อกฎหมายล่าสุด ไม่ใช่หนังสือรับรอง',
        'gis_demo':'GIS และตำแหน่งผังเป็นข้อมูลสมมติ ใช้ PDF จริงเพื่อทดสอบเท่านั้น ห้ามนำไปใช้กับทรัพย์จริง',
        'gis_import':'GIS จากไฟล์ที่ผู้ใช้นำเข้า ยังไม่ได้ยืนยันแหล่งที่มา รุ่นข้อมูล หรือตำแหน่งโดย DPT ไม่ใช่ผลอนุญาต'
    }[mode]
    if not single:warning+=' · ไม่สรุปสิทธิ์หรือพื้นที่ขายรวมของแปลงจากผลหลายโซน/ข้อมูลไม่ครบ'
    # The layout scenario is geometric arithmetic and not a legal cap.
    layout=layout_scenario(area,body.get('layout_nonpark_m2'),as_of) if single else None
    if not single and body.get('layout_nonpark_m2') is not None:
        # Validate user input even if no aggregate scenario is returned.
        v=body['layout_nonpark_m2']
        if type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=area:
            raise ValueError('layout_nonpark_m2 must be between 0 and parcel area')
    missing=MANIFEST['unresolved']+['ตรวจผังฉบับที่มีผลบังคับใช้ ณ วันที่ประเมิน และยืนยันข้อมูลกับหน่วยงาน',
        'จำนวนแปลงย่อย เขตทาง รูปแปลง จุดระบายน้ำ และข้อจำกัดเฉพาะพื้นที่']
    if not single:missing+=['แยกพิจารณาแต่ละโซนและตรวจพื้นที่ไม่ครอบคลุม/ทับซ้อน ก่อนสรุปทั้งโครงการ']
    result={'run_id':str(uuid4()),'synthetic':False,'hypothetical_site':mode=='gis_demo',
        'gis_synthetic':mode=='gis_demo','mode':mode,'date':str(as_of),'warning':warning,
        'geometry_hash':overlay['geometry_hash'],'estimated_area_m2':area,'area_method':overlay['area_method'],
        'input':{'geometry':geom,'facts':{'road_width_m':road}},'gis_overlay':overlay,
        'zone_assessments':per_zone,'dpt_context':ctx,'corpus':corpus_health(),
        'missing':missing,'results':rows,'layout_scenario':layout,'alternatives':[]}
    result['development_summary']=build_summary(result,facts,road,geom)
    return result

def assess(body,jobs,job_inputs):
    if not isinstance(body,dict):raise ValueError('JSON object required')
    if body.get('mode')=='demo':return demo_assess(body)
    if body.get('mode') in ('gis','gis_demo','gis_import'):return gis_assess(body)
    if body.get('mode') in ('pdf_demo','actual','manual_review'):
        facts=validate_facts(body.get('summary_facts'))
        road=road_fact(body.get('road_width_m'))
        if body['mode']=='actual':result=actual_assess(body,jobs,job_inputs)
        elif body['mode']=='manual_review':result=manual_review(body)
        else:result=pdf_demo(body)
        geometry=validate_polygon(body.get('geometry'))[0] if body['mode']!='pdf_demo' else None
        result['development_summary']=build_summary(result,facts,road,geometry)
        return result
    raise ValueError('mode must be gis, gis_demo, gis_import, demo, pdf_demo, manual_review or actual')
