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
 s=str(value or '').translate(THAI_DIGITS).strip()
 m=re.fullmatch(r'(?:บริเวณ\s*[:：]?\s*)?(?:หมายเลข\s*)?(?:[ก-ฮ]{1,3}\.\s*)?(\d{1,3}(?:\.\d{1,3})?)',s)
 return m[1] if m else None
def legend_row(pid,code):
 if not code:return None
 parts=code.split('.'); a=int(parts[0]); b=int(parts[1]) if len(parts)==2 else None
 for k,n,color,clause in LEGENDS.get(pid,[]):
  if k==a and ((n==0 and b is None) or (b is not None and 1<=b<=n)):
   return {'color':'สี'+color,'clause':clause}
 return None
def zoning_identity(plan_name,code,*color_fields):
 code=normalize_code(code); pid=plan_id(plan_name)
 names='|'.join(str(v or '') for v in color_fields)
 # Longest first to avoid confusing light green with green.
 match=re.search(r'สี\s*(เขียวมีกรอบ|เขียวมะกอก|เขียวอ่อน|ม่วงอ่อน|เทาอ่อน|น้ำเงิน|น้ําเงิน|เหลือง|ชมพู|ม่วง|เขียว|ส้ม|แดง|ขาว)',names)
 color=('สี'+match[1].replace('น้ํา','น้ำ')) if match else None
 info=legend_row(pid,code)
 year=re.search(r'(?:พ\.\s*ศ\.\s*)?(25\d{2})',str(plan_name or '').translate(THAI_DIGITS))
 compatible=not year or (pid and (int(year[1])==YEARS[pid] or (pid=='tkl' and int(year[1]) in (2565,2568))))
 source='DPT explicit text' if color else None
 if not color and info and compatible:color=info['color'];source='PDF legend candidate (original edition)'
 conflict=bool(info and color and compatible and color!=info['color'])
 return {'zone_color':color,'zone_code':code,'routing':{'plan_id':pid,'plan_name':plan_name or None,'plan_year':int(year[1]) if year else None,'color_source':source,'legend_conflict':conflict,'edition_matches_original':bool(compatible),'clause_candidate':info['clause'] if info and compatible and not conflict else None}}
