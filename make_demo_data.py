"""All text, maps, rules and labels are invented for software testing."""
import json
from pathlib import Path
root=Path(__file__).parent/'data'
root.mkdir(exist_ok=True)
types={'detached':'บ้านเดี่ยว','semi_detached':'บ้านแฝด','townhouse':'บ้านแถว','agriculture':'เกษตรกรรม'}
rules=[]
def add(zone, typ, effect, threshold=None, version='2025-DEMO', start='2025-01-01', end=None):
    number=f'{zone}-{typ}-{version}'
    if effect=='prohibited':
        clause=f'บริเวณ {zone} ห้ามใช้ประโยชน์เพื่อ{types[typ]} ตามข้อสมมติ {number}'
    elif effect=='conditional':
        clause=f'บริเวณ {zone} อนุญาต{types[typ]}เมื่อเขตทางมีความกว้างไม่น้อยกว่า {threshold:g} เมตร ตามข้อสมมติ {number}'
    else:
        clause=f'บริเวณ {zone} อนุญาต{types[typ]}ตามข้อสมมติ {number}'
    rules.append(dict(id=number,document='เอกสารสมมติ DEMO — ไม่ใช่กฎหมายไทย',clause=number,page=len(rules)+1,source='demo://fictional-corpus/'+version,version=version,valid_from=start,valid_to=end,zone=zone,use=typ,text=clause,effect=effect,conditions=[] if threshold is None else [dict(field='road_width_m',op='>=',value=threshold,unit='m')],reviewed=True,synthetic=True))
for zone in ['DEMO-RES','DEMO-MIX','DEMO-PROT']:
    for typ in list(types)[:3]:
        if zone=='DEMO-RES':
            add(zone,typ,'conditional',{'detached':7.3,'semi_detached':9.1,'townhouse':11.7}[typ])
        elif zone=='DEMO-MIX':
            add(zone,typ,'prohibited' if typ=='townhouse' else 'eligible')
        else: add(zone,typ,'prohibited')
    add(zone,'agriculture','eligible' if zone=='DEMO-PROT' else 'conditional',None if zone=='DEMO-PROT' else 5.4)
# Stale clause with the same subject; must not be used for 2025 or later.
add('DEMO-RES','detached','prohibited',version='2024-DEMO',start='2024-01-01',end='2024-12-31')
(root/'legal_corpus.demo.json').write_text(json.dumps(rules,ensure_ascii=False,indent=2),encoding='utf8')
# 10 cases x 10 replicates; each is an explicitly synthetic case with an independent expected result.
templates=[
('res-wide',['DEMO-RES'],15,('eligible','eligible','eligible')),
('res-mid',['DEMO-RES'],10,('eligible','eligible','conditional')),
('res-narrow',['DEMO-RES'],8,('eligible','conditional','conditional')),
('res-boundary',['DEMO-RES'],9.1,('eligible','eligible','conditional')),
('res-missing',['DEMO-RES'],None,('needs_info','needs_info','needs_info')),
('mixed',['DEMO-MIX'],None,('eligible','eligible','prohibited')),
('protected',['DEMO-PROT'],None,('prohibited','prohibited','prohibited')),
('cross-res-mix',['DEMO-RES','DEMO-MIX'],12,('eligible','eligible','prohibited')),
('cross-res-prot',['DEMO-RES','DEMO-PROT'],12,('prohibited','prohibited','prohibited')),
('unmapped',['DEMO-UNKNOWN'],12,('needs_info','needs_info','needs_info')),
]
cases=[]
for i in range(100):
    name,zones,width,statuses=templates[i%len(templates)]
    cases.append(dict(case_id=f'DEMO-PT-{i+1:03}',scenario=name,synthetic=True,date='2026-12-18',zones=zones,facts={'road_width_m':width,'area_m2':1600+80*i},expected=dict(zip(list(types)[:3],statuses))))
(root/'parcels.demo.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf8')
