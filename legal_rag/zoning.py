"""DPT boundary: no DPT legal descriptions. Map only known PDF legend ranges."""
import re,unicodedata
THAI_DIGITS=str.maketrans('๐๑๒๓๔๕๖๗๘๙','0123456789')
# Plan-specific code/color mapping transcribed from original gazette legends,
# NOT a current-law certification. Prefix, maximum sub-number, color, clause.
LEGENDS={
 'province':[(1,26,'ชมพู',8),(2,11,'ม่วง',9),(3,4,'ม่วงอ่อน',10),(4,25,'เขียว',11),(5,0,'เขียวอ่อน',12),(6,0,'เขียวมะกอก',13),(7,0,'เทาอ่อน',14)],
 'lamlukka':[(1,28,'เหลือง',7),(2,12,'ส้ม',8),(3,7,'แดง',9),(4,5,'ม่วง',10),(5,2,'ม่วงอ่อน',11),(6,31,'เขียว',12),(7,2,'เขียวมีกรอบ',13),(8,44,'เขียวมะกอก',14),(9,38,'เทาอ่อน',15),(10,30,'น้ำเงิน',16)],
 'nongsuea':[(1,21,'เหลือง',7),(2,5,'ส้ม',8),(3,3,'แดง',9),(4,0,'ม่วงอ่อน',10),(5,84,'เขียว',11),(6,154,'เขียวมีกรอบ',12),(7,0,'เขียวอ่อน',13),(8,51,'เขียวมะกอก',14),(9,40,'เทาอ่อน',15),(10,17,'น้ำเงิน',16)]
}
# TKL: map legend in PT_TKL_AMEND_2565.pdf page 3 (gazette map).
# Original number ranges cross-checked against the published 2552 text copy;
# the original PDF is still missing, so these are color candidates only.
# A later amendment created 2.6/1 and 3.15; handle separately.
TKL_RANGES={1:(40,'เหลือง'),2:(22,'ส้ม'),3:(14,'แดง'),4:(6,'ม่วง'),5:(0,'ม่วงอ่อน'),6:(17,'เขียว'),7:(12,'เขียวมะกอก'),8:(4,'เทาอ่อน'),9:(10,'น้ำเงิน')}
TKL_LEGEND_PDF='/api/v1/legal/pdf/PT_TKL_AMEND_2565#page=3'
PLAN_DOCS={'province':'PT_PROVINCE_2558','lamlukka':'PT_LAMLUKKA_2555','nongsuea':'PT_NONGSUEA_2550','tkl':'PT_TKL_2552','city':'PT_CITY_2546'}
YEARS={'province':2558,'lamlukka':2555,'nongsuea':2550,'tkl':2552,'city':2546}
def plan_id(name):
 s=re.sub(r'\s+','',unicodedata.normalize('NFC',str(name or '').replace('ํา','ำ')).translate(THAI_DIGITS))
 if 'ท่าโขลง' in s and 'คลองหลวง' in s and 'รังสิต' in s:return 'tkl'
 if 'ลำลูกกา' in s and 'บึงยี่โถ' in s:return 'lamlukka'
 if 'หนองเสือ' in s and 'คลองหลวง' in s and 'ธัญบุรี' in s:return 'nongsuea'
 if 'ผังเมืองรวมจังหวัดปทุมธานี' in s:return 'province'
 if 'ผังเมืองรวมเมืองปทุมธานี' in s:return 'city'
 return None
def normalize_code(value):
 s=unicodedata.normalize('NFC',str(value or '')).translate(THAI_DIGITS).strip()
 s=re.sub(r'\s*([./])\s*',r'\1',s)
 m=re.fullmatch(r'(?:บริเวณ\s*[:：]?\s*)?(?:หมายเลข\s*)?(?:[ก-ฮ]{1,3}\.\s*)?(\d{1,3}(?:\.\d{1,3})?(?:/\d{1,3})?)',s)
 return m[1] if m else None
def legend_row(pid,code):
 if not code:return None
 if pid=='tkl':
  if code=='2.6/1':return {'color':'สีส้ม','clause':None}
  if code=='3.15':return {'color':'สีแดง','clause':None}
  if '/' in code:return None
  p=code.split('.'); a=int(p[0]); b=int(p[1]) if len(p)==2 else None
  if a in TKL_RANGES:
   n,color=TKL_RANGES[a]
   if (n==0 and b is None) or (b is not None and 1<=b<=n):return {'color':'สี'+color,'clause':None}
  return None
 if '/' in code:return None
 parts=code.split('.'); a=int(parts[0]); b=int(parts[1]) if len(parts)==2 else None
 for k,n,color,clause in LEGENDS.get(pid,[]):
  if k==a and ((n==0 and b is None) or (b is not None and 1<=b<=n)):
   return {'color':'สี'+color,'clause':clause}
 return None
COLORS=('เขียวมีกรอบ','เขียวมะกอก','เขียวอ่อน','ม่วงอ่อน','เทาอ่อน','น้ำเงิน','เหลือง','ชมพู','ม่วง','เขียว','ส้ม','แดง','ขาว','เทา')
def explicit_color(value):
 text=unicodedata.normalize('NFC',str(value or '')).replace('น้ํา','น้ำ').replace('ํา','ำ').strip()
 compact=re.sub(r'\s+','',text)
 if compact in COLORS:return 'สี'+compact
 # Read explicit named color only, not raw RGB or arbitrary descriptions.
 match=re.search(r'สี\s*('+'|'.join(COLORS)+r')(?![ก-๙])',text)
 return 'สี'+match[1] if match else None

def zoning_identity(plan_name,code,*color_fields):
 code=normalize_code(code); pid=plan_id(plan_name)
 explicit={c for v in color_fields if (c:=explicit_color(v))}
 color=next(iter(explicit)) if len(explicit)==1 else None
 info=legend_row(pid,code)
 year=re.search(r'(?:พ\.\s*ศ\.\s*)?(25\d{2})',str(plan_name or '').translate(THAI_DIGITS))
 compatible=not year or (pid and (int(year[1])==YEARS[pid] or (pid=='tkl' and int(year[1]) in (2565,2568))))
 # 3.15 appeared in the later local ordinance; only auto-supply the color
 # if that edition is explicitly indicated. Do not infer changed-zone 2.6/1
 # for the original 2552 edition.
 if pid=='tkl' and code=='3.15' and (not year or int(year[1])!=2568) and not color:info=None
 if pid=='tkl' and code=='2.6/1' and year and int(year[1])==2552:info=None
 source='DPT explicit text' if color else None
 if not color and not explicit and info and compatible:
  color=info['color'];source='PDF legend candidate (TKL 2565 map, not verified current)' if pid=='tkl' else 'PDF legend candidate (original edition)'
 conflict=len(explicit)>1 or bool(info and color and compatible and color!=info['color'])
 routing={'plan_id':pid,'plan_name':plan_name or None,'plan_year':int(year[1]) if year else None,'color_source':source,'legend_conflict':conflict,'edition_matches_original':bool(compatible),'clause_candidate':info['clause'] if info and compatible and not conflict else None}
 if source and source.startswith('PDF') and pid=='tkl':routing['color_evidence_pdf']=('/api/v1/legal/pdf/PT_TKL_AMEND_2568#page=1' if code=='3.15' else TKL_LEGEND_PDF)
 return {'zone_color':color,'zone_code':code,'routing':routing}
