"""Pathum Thani PDF RAG: source-bound page chunks, plan routing, cautious legal screening.

No external inference service is needed for retrieval. Optional local Qwen generates
candidate explanations only; rule-derived original-edition indicators remain separate.
"""
import hashlib,json,math,os,re,unicodedata,urllib.request
from collections import Counter
from functools import lru_cache
from pathlib import Path
from datetime import date
import fitz
from .zoning import PLAN_DOCS,legend_row
ROOT=Path(__file__).resolve().parents[1]/'legal_pdfs'
MANIFEST=json.loads((ROOT/'manifest.json').read_text(encoding='utf-8'))
DOCS={x['id']:x for x in MANIFEST['documents']}
# Map legacy Thai PDF glyphs into Unicode. Retain page numbers; this is normalized
# extracted text, not a transcription certified against every printed glyph.
TRANS=str.maketrans({**{chr(0xe50+i):str(i) for i in range(10)},
 **dict(zip(map(chr,range(0xf70a,0xf70f)),'่้๊๋์')),0xf70f:'ิ',0xf710:'ี',0xf711:'ึ',0xf712:'็',0xf713:'่',0xf714:'้',0xf715:'๊',0xf716:'๋',0xf717:'์',0xf718:'ุ',0xf719:'ู'})
def norm(s):
 return re.sub(r'\s+',' ',unicodedata.normalize('NFC',str(s).translate(TRANS)).replace('ํา','ำ')).strip()
def compact(s): return re.sub(r'\s+','',norm(s))
def grams(s):
 s=compact(s)
 return Counter(s[i:i+3] for i in range(max(0,len(s)-2)))
@lru_cache(maxsize=None)
def pages(doc_id):
 d=DOCS[doc_id]
 if not d.get('file') or d['index_status'] not in ('indexable','ocr_unverified'):return {}
 p=ROOT/d['file']
 if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=d['sha256']:return {}
 if d['index_status']=='ocr_unverified':
  side=ROOT/d['ocr_file']
  if not side.is_file() or hashlib.sha256(side.read_bytes()).hexdigest()!=d['ocr_sha256']:return {}
  return {int(k):v for k,v in json.loads(side.read_text(encoding='utf-8')).items() if len(v)>80}
 with fitz.open(p) as f:
  return {i+1:pg.get_text() for i,pg in enumerate(f) if len(pg.get_text().strip())>80}
@lru_cache(maxsize=None)
def clauses(doc_id):
 # Clause boundaries in the body, never carry into the gazette's attached schedules.
 # PDF page header is stripped; maintain each clause's page-level segments.
 result={}; cur=None
 for p,raw in pages(doc_id).items():
  if DOCS[doc_id]['category']=='zoning' and p>18:break
  if DOCS[doc_id]['category'] not in ('zoning','subdivision'):break
  for line in raw.splitlines():
   line=norm(line)
   if not line or re.match(r'^(หน้า\s+\d|เล่ม\s+\d|ราชกิจจานุเบกษา|\d+\s+(มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|มิถุนายน|กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม)\s+\d+)',line):continue
   m=re.match(r'^ข้อ\s+(\d+)\s+',line)
   if m:cur=int(m[1])
   if cur is not None:result.setdefault(cur,{}).setdefault(p,[]).append(line)
 return {n:{p:' '.join(v) for p,v in pg.items()} for n,pg in result.items()}
def evidence(doc_id,p,text,clause=None,score=None):
 d=DOCS[doc_id]
 return {'id':hashlib.sha256((doc_id+str(p)+text).encode()).hexdigest()[:16],
 'document_id':doc_id,'document':d['title'],'clause':str(clause) if clause else None,'page':p,
 'source':d['source_url'],'local_pdf':'/api/v1/legal/pdf/'+doc_id+'#page='+str(p),
 'text':text,'version':d['published'],'sha256':d['sha256'],'retrieval_score':score,
 'synthetic':False,'extraction':'ocr_unverified' if d['index_status']=='ocr_unverified' else 'normalized_pdf_text','verified_current':False}
def chunk_text(s,limit=750,overlap=120):
 s=norm(s)
 for start in range(0,len(s),limit-overlap):
  x=s[start:start+limit]
  if len(x)>25:yield x
def match_evidence(doc_id,clause,needle):
 """Find real page + exact extracted context; no citation when phrase absent."""
 for p,s in clauses(doc_id).get(clause,{}).items():
  # Some Thai line wraps insert spaces. Map compact string to positions.
  target=compact(needle); indices=[i for i,c in enumerate(s) if not c.isspace()]
  plain=''.join(s[i] for i in indices); at=plain.find(target)
  if at>=0:
   a=indices[at]; b=indices[at+len(target)-1]+1
   return evidence(doc_id,p,s[max(0,a-90):min(len(s),b+100)],clause,1.0)
 return None
def rank(rows,query,k):
 q=grams(query); cs=[grams(x[3]) for x in rows]; df=Counter(g for c in cs for g in c)
 if not rows:return []
 def vec(c):return {g:(1+math.log(v))*(1+math.log((len(rows)+1)/(df[g]+1))) for g,v in c.items() if g in df}
 qv=vec(q); qn=math.sqrt(sum(v*v for v in qv.values()))
 ranked=[]
 for row,c in zip(rows,cs):
  v=vec(c); den=qn*math.sqrt(sum(n*n for n in v.values()))
  score=sum(n*v.get(g,0) for g,n in qv.items())/den if den else 0
  ranked.append((score,row))
 return [evidence(d,p,t,n,round(s,4)) for s,(d,p,n,t) in sorted(ranked,key=lambda x:x[0],reverse=True)[:k] if s>0]
QUERIES={'detached':'บ้านเดี่ยว','semi_detached':'บ้านแฝด','townhouse':'บ้านแถว'}
def retrieve(ctx,use,as_of):
 """Separate exact plan/zone clause from general statutes. No cross-plan retrieval."""
 pid=ctx['routing']['plan_id']; n=ctx['routing'].get('clause_candidate'); ds=PLAN_DOCS.get(pid)
 q=QUERIES[use]+' จัดสรรที่ดินเพื่อการอยู่อาศัย ห้าม เว้นแต่ ที่ว่าง ร้อยละ เขตทาง คลอง'
 zone=[]
 if ds and n and DOCS[ds].get('published') and DOCS[ds]['published']<=str(as_of):
  for p,t in clauses(ds).get(n,{}).items():
   zone.extend((ds,p,n,x) for x in chunk_text(t))
 # amendments in the matching plan are not replaced by provincial fallback
 for d in DOCS.values():
  if d['plan']==pid and d['category']=='amendment' and (not d['published'] or d['published']<=str(as_of)):
   for p,t in pages(d['id']).items():zone.extend((d['id'],p,None,x) for x in chunk_text(t))
 common=[]
 for n2 in (9,10,14,16,17,18,33,34,35,36) if str(as_of)>='2009-04-27' else ():
  for p,t in clauses('PT_SUBDIVISION_2552').get(n2,{}).items():
   common.extend(('PT_SUBDIVISION_2552',p,n2,x) for x in chunk_text(t))
 other=[]
 for d in DOCS.values():
  if d['plan']=='all' and d['category'] in ('building','act','act_amendment','environment') and (not d.get('effective_from') or d['effective_from']<=str(as_of)) and (not d['published'] or d['published']<=str(as_of)):
   for p,t in pages(d['id']).items():
    other.extend((d['id'],p,None,x) for x in chunk_text(t))
 return rank(zone,q,5)+rank(common,q,4)+rank(other,q+' ระยะร่น อาคาร',3)

def candidate(ctx,use,as_of):
 """Limited original-text indicators, never final legal permission.
 Rule phrases must actually be found in the corresponding PDF clause.
 """
 pid=ctx['routing']['plan_id']; code=ctx['zone_code']; n=ctx['routing'].get('clause_candidate'); doc=PLAN_DOCS.get(pid)
 out={'screening_status':'unknown','conditions':[],'percentages':[],'evidence':[],
      'reason':'ไม่พบเงื่อนไขที่ตรวจจับได้จากผังและฉบับที่ตรงกัน'}
 if not doc or not n or not DOCS[doc].get('published') or DOCS[doc]['published']>str(as_of):return out
 def add(needle,condition):
  e=match_evidence(doc,n,needle)
  if e:
   out['conditions'].append({'text':condition,'citation_id':e['id'],'source':'original_edition'})
   out['evidence'].append(e)
  return e
 def pct(needle,val,scope,kind,title):
  e=add(needle,title)
  if e:out['percentages'].append({'value':val,'denominator':scope,'kind':kind,'applies_to':title,'citation_id':e['id']})
  return e
 # Strict prohibition only with verified location-specific text and original clause;
 # headline remains needs_info because legal validity + geometry are unverified.
 if (pid=='province' and n==9) or (pid=='lamlukka' and n in (10,11)):
  if add('จัดสรรที่ดินเพื่อการอยู่อาศัย','พบรายการข้อห้ามจัดสรรเพื่อการอยู่อาศัยในฉบับต้นฉบับ'):
   out.update(screening_status='prohibition_candidate',reason='พบข้อห้ามตามตัวบทฉบับต้นฉบับ ต้องยืนยันฉบับปัจจุบันและขอบเขตแปลง')
 elif pid=='lamlukka' and code=='6.30':
  if add('ในบริเวณหมายเลข 6.30','บริเวณ 6.30 มีข้อห้ามเฉพาะ รวมถึงจัดสรรเพื่อการอยู่อาศัย') and add('จัดสรรที่ดินเพื่อการอยู่อาศัย','ตรวจข้อห้ามเฉพาะบริเวณ'):
   out.update(screening_status='prohibition_candidate',reason='ข้อห้ามเฉพาะบริเวณ 6.30 ใน PDF ฉบับ 2555')
 elif (pid=='province' and n in (8,11)) or (pid=='lamlukka' and n in (7,8,9,12)) or (pid=='nongsuea' and n in (7,8,9,11)):
  if add('การอยู่อาศัย','ประเภทการอยู่อาศัยปรากฏในข้อกำหนด ต้องตรวจรายการห้ามและข้อยกเว้นทั้งหมด'):
   out.update(screening_status='residential_candidate',reason='พบการใช้เพื่ออยู่อาศัยในตัวบทฉบับต้นฉบับ แต่ยังไม่ใช่สิทธิอนุญาตจัดสรร')
  if pid=='nongsuea' and n==11 and use=='townhouse':
   if pct('การอยู่อาศัยประเภทบ้านแถว เว้นแต่เป็นการดำเนินการในโครงการจัดสรรที่ดินเพื่อ การอยู่อาศัย และมีพื้นที่ไม่เกินร้อยละห้าของพื้นที่โครงการทั้งหมด',5,'whole_subdivision_project','maximum','บ้านแถวเป็นส่วนหนึ่งของโครงการจัดสรรเพื่ออยู่อาศัย ไม่เกิน 5% ของโครงการทั้งหมด'):
    out.update(screening_status='conditional_candidate',reason='พบข้อยกเว้นเฉพาะบ้านแถวในโครงการจัดสรรตามข้อ 11 ฉบับ 2550')
  if pid=='nongsuea' and n==11 and use=='detached':
   pct('การอยู่อาศัยประเภทบ้านเดี่ยวและกิจการอื่น ให้มีที่ว่างไม่น้อย กว่าร้อยละเจ็ดสิบของแปลงที่ดินที่ยื่นขออนุญาต',70,'permit_parcel','minimum_open_space','บ้านเดี่ยว: ที่ว่างขั้นต่ำ 70% ของแปลงที่ยื่นขออนุญาต (ไม่ใช่พื้นที่ขาย)')
  if pid=='lamlukka' and n==12 and use=='townhouse':
   pct('หรือบ้านแถว ให้มีที่ว่างไม่น้อยกว่าร้อยละสามสิบของแปลงที่ดินที่ยื่นขออนุญาต',30,'permit_parcel','minimum_open_space','บ้านแถว: ที่ว่างขั้นต่ำ 30% ของแปลงที่ยื่นขออนุญาต')
 # Explicit other-use quota: never assign it to the requested housing use.
 if pid=='province' and n in (8,9,10,11):
  num=20 if n==11 else 15; word='ยี่สิบ' if n==11 else 'สิบห้า'
  pct('ให้ใช้ได้ไม่เกินร้อยละ'+word+'ของที่ดินประเภทนี้ในแต่ละบริเวณ',num,'entire_zone','other_use_maximum','โควตากิจการอื่นทั้งบริเวณ ไม่ใช่ % ของแปลงนี้')
 # General subdivision size, retrieved and bound to source under Clause 9.
 if str(as_of)<'2009-04-27':return out
 subkey={'detached':('บ้านเดี่ยว','บ้านเดี่ยว: ข้อ 9.1 แปลงย่อย 50 ตร.ว. ตามเงื่อนไขขนาด 10 ม.; หากขนาดไม่ได้ตามเกณฑ์ต้อง 60 ตร.ว.'),
 'semi_detached':('บ้านแฝด','บ้านแฝด: ข้อ 9.2 หน้ากว้างขั้นต่ำ 8 ม. พื้นที่ขั้นต่ำ 35 ตร.ว.'),
 'townhouse':('บ้านแถว','บ้านแถว: ข้อ 9.3 หน้ากว้างขั้นต่ำ 4 ม. พื้นที่ขั้นต่ำ 16 ตร.ว.')}
 needle,txt=subkey[use]; e=match_evidence('PT_SUBDIVISION_2552',9,needle)
 if e:
  out['conditions'].append({'text':txt+' (ฉบับ 2552 ต้องตรวจฉบับล่าสุด)','citation_id':e['id'],'source':'original_edition'})
  out['evidence'].append(e)
 for clause,needle,txt in [
  (10,'ระยะห่างของตัวอาคารจากเขตที่ดิน','ระยะร่นอาคารและช่องว่างระหว่างแปลง: ตรวจข้อ 10 ร่วมกับกฎหมายควบคุมอาคาร'),
  (17,'ถนนที่ใช้เป็นทางเข้าออกสู่ที่ดินแปลงย่อย','ถนนและเขตทาง: ตรวจข้อ 17 ตามจำนวนแปลงย่อยและขนาดโครงการ; ต้องมีข้อมูลจริงและข้อยกเว้น'),
  (18,'ถนนที่เป็นทางเข้าออกของโครงการจัดสรรที่ดิน','ทางเข้าออกโครงการที่บรรจบทางสาธารณะ: ตรวจข้อ 18 และภาระจำยอม'),
  (14,'ระบบการระบายน้ำ','ต้องตรวจระบบระบายน้ำและการอนุญาตใช้แหล่งรองรับน้ำตามข้อ 14')]:
  e=match_evidence('PT_SUBDIVISION_2552',clause,needle)
  if e:
   out['conditions'].append({'text':txt+' (ฉบับ 2552)','citation_id':e['id'],'source':'original_edition'})
   out['evidence'].append(e)
 e=match_evidence('PT_SUBDIVISION_2552',34,'คำนวณจากพื้นที่จัดจำหน่าย ไม่น้อยกว่าร้อยละ 5')
 if e:
  out['evidence'].append(e);out['conditions'].append({'text':'สวน/สนามเด็กเล่น/สนามกีฬา ตามเกณฑ์พื้นที่จัดจำหน่ายขั้นต่ำ 5% (ข้อ 34 ฉบับ 2552)','citation_id':e['id'],'source':'original_edition'})
  out['percentages'].append({'value':5,'kind':'minimum_common_area','denominator':'saleable_area','applies_to':'สวน/สนามเด็กเล่น/สนามกีฬา','citation_id':e['id']})
 return out

def generate_grounded(ctx,use,evidences,as_of):
 """Optional Qwen via Ollama. Validate evidence IDs and verbatim quote, never trust
 generated percentages or legal decisions. Return only candidate commentary."""
 model=os.getenv('OLLAMA_MODEL')
 if not model:return {'status':'not_configured','claims':[]}
 if not evidences:return {'status':'no_evidence','claims':[]}
 evidence_map={x['id']:x for x in evidences}
 prompt={'task':'วิเคราะห์หลักฐาน PDF สำหรับจัดสรรบ้าน'+QUERIES[use]+' ตอบ JSON claims เท่านั้น แต่ละ claim มี citation_id, quote (ข้อความที่คัดลอกตรงจาก evidence), explanation (ข้อสังเกตภาษาไทย). ไม่ชี้ขาดสิทธิ ไม่คำนวณเปอร์เซ็นต์จากทั้งบริเวณเป็นพื้นที่แปลง ไม่ใช้ความรู้ภายนอก หลีกเลี่ยงข้อมูลไม่ครบ','zone':ctx,'date':str(as_of),'evidence':[{'id':x['id'],'page':x['page'],'clause':x['clause'],'text':x['text']} for x in evidences]}
 try:
  req=urllib.request.Request('http://127.0.0.1:11434/api/generate',data=json.dumps({'model':model,'prompt':json.dumps(prompt,ensure_ascii=False),'stream':False,'format':'json','options':{'temperature':0}},ensure_ascii=False).encode(),headers={'Content-Type':'application/json'})
  with urllib.request.urlopen(req,timeout=45) as response:r=json.loads(response.read())
  result=json.loads(r['response']);claims=[]
  for v in result.get('claims',[])[:6]:
   if not isinstance(v,dict):continue
   ev=evidence_map.get(v.get('citation_id'));quote=v.get('quote');ex=v.get('explanation')
   if ev and isinstance(quote,str) and isinstance(ex,str) and 12<=len(quote)<=600 and compact(quote) in compact(ev['text']):
    claims.append({'citation_id':ev['id'],'quote':quote,'explanation':ex[:500]})
  return {'status':'candidate_only' if claims else 'no_valid_claims','claims':claims}
 except Exception as exc:return {'status':'model_unavailable','claims':[],'error':type(exc).__name__}

def evaluate_pdf(ctx,use,as_of):
 reasons=[]
 if not ctx or not ctx.get('zone_code') or not ctx.get('zone_color') or not ctx['routing'].get('plan_id'):
  return {'screening_status':'unknown','reason':'ขาดสีผัง/หมายเลข/ชื่อผังที่ระบุตัวตนได้','conditions':[],'percentages':[],'evidence':[],'model':{'status':'no_context','claims':[]}}
 if ctx['routing'].get('legend_conflict') or not ctx['routing'].get('edition_matches_original'):
  return {'screening_status':'unknown','reason':'สี/เลขไม่สอดคล้องกับ PDF ต้นฉบับ หรือฉบับผังไม่ตรงกัน ต้องตรวจสอบก่อน','conditions':[],'percentages':[],'evidence':[],'model':{'status':'no_context','claims':[]}}
 original=candidate(ctx,use,as_of)
 if ctx['routing']['plan_id']=='tkl' and ctx['zone_code']=='3.15' and ctx['zone_color']=='สีแดง' and str(as_of)>='2026-01-15' and pages('PT_TKL_AMEND_2568'):
  quote='ที่ดินในบริเวณหมายเลข ๓.๑๕ ที่กำหนดไว้เป็นสีแดง ให้เป็นที่ดินประเภทพาณิชยกรรมและที่อยู่อาศัยหนาแน่นมาก'
  ev=evidence('PT_TKL_AMEND_2568',1,quote,3,1.0)
  ev['extraction']='visually_checked_fragment'
  original['evidence'].append(ev)
  original['conditions'].append({'text':'พบการเพิ่มบริเวณ 3.15 สีแดงในเทศบัญญัติ 2568 แต่ยังขาด PDF ข้อกำหนดหลัก 2552','citation_id':ev['id'],'source':'amendment'})
 if str(as_of)>='2024-01-05' and pages('NATIONAL_EIA_2566'):
  # Manually compared row 28 (page 23) to rendered Gazette PDF. Not OCR digits.
  quote='การจัดสรรที่ดินเพื่อเป็นที่อยู่อาศัยหรือเพื่อประกอบการพาณิชย์ตามกฎหมายว่าด้วยการจัดสรรที่ดิน — ที่มีจำนวนที่ดินแปลงย่อยตั้งแต่ ๕๐๐ แปลงขึ้นไป หรือมีเนื้อที่เกินกว่า ๑๐๐ ไร่'
  ev=evidence('NATIONAL_EIA_2566',23,quote,None,1.0);ev['extraction']='visually_checked_fragment'
  original['evidence'].append(ev)
  original['conditions'].append({'text':'เงื่อนไข EIA ลำดับ 28 ในประกาศ พ.ศ. 2566: ตั้งแต่ 500 แปลงย่อยหรือเกิน 100 ไร่ ต้องตรวจขนาดโครงการและฉบับแก้ไข/เงื่อนไขพื้นที่ล่าสุด','citation_id':ev['id'],'source':'original_edition'})
 retrieved=retrieve(ctx,use,as_of)
 combined={x['id']:x for x in original['evidence']+retrieved}
 original['evidence']=list(combined.values())
 original['model']=generate_grounded(ctx,use,[e for e in original['evidence'] if e['extraction']!='ocr_unverified'],as_of)
 return original

def corpus_health():
 return {'documents':len(DOCS),'pdfs_downloaded':sum(bool(d['file']) for d in DOCS.values()),
 'indexable':sum(d['index_status']=='indexable' for d in DOCS.values()),'ocr_required':sum(d['index_status'] in ('manual_ocr_required','ocr_unverified') for d in DOCS.values()),
 'missing_pdf':[x['title'] for x in DOCS.values() if not x['file']],
 'current_law_verified':False}
