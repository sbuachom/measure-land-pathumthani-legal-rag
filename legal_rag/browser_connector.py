"""Client-browser DPT result adapter. These are browser-supplied observations,
not independently authenticated DPT server responses. Only identity fields are
accepted; zoning text, rule overrides and arbitrary URLs are rejected.
"""
from .dpt_identity import merge_identity,complete
from .dpt_symbol import decode_dpt_symbol,is_dpt_usecode_url

PAGE_LIMITS={'plan_name':240,'landuse_name':240,'area_text':90,'color':120,'effective_date':240,'symbol_url':1024,'symbol_data':512*1024}
ERROR_LABELS={
    'DPT_PAGE_LOAD_TIMEOUT':'DPT โหลดหน้าแผนที่ไม่ทันบน Chrome ผู้ใช้',
    'DPT_SEARCH_MENU_TIMEOUT':'DPT ยังเปิดเมนูค้นหาไม่ได้บน Chrome ผู้ใช้',
    'DPT_RESULT_TIMEOUT':'DPT ยังไม่ส่งสีหรือหมายเลขที่อ่านได้ภายในเวลา',
    'DPT_NO_RESULT':'DPT แจ้งว่าไม่พบข้อมูลสำหรับพิกัดนี้',
    'DPT_BANGKOK_ALERT':'DPT แจ้งให้ตรวจสอบพื้นที่กรุงเทพมหานครแยกต่างหาก',
    'DPT_COORDINATE_NOT_ACCEPTED':'ช่องพิกัด DPT ไม่รับตำแหน่งที่ส่งไป',
    'DPT_CONNECTOR_BUSY':'Chrome Connector กำลังตรวจพิกัดอื่นอยู่',
    'DPT_TAB_CLOSED':'แท็บ DPT ถูกปิดก่อนตรวจเสร็จ',
}

def browser_result(payload):
    if not isinstance(payload,dict) or type(payload.get('ok')) is not bool:raise ValueError('invalid browser result')
    if payload['ok'] is False:
        if set(payload)-{'ok','error'} or not isinstance(payload.get('error'),str) or len(payload['error'])>120:raise ValueError('invalid browser failure')
        return {'success':True,'provider':'dpt','source':'DPT ผ่าน Chrome ผู้ใช้ (ไม่ได้ยืนยันฝั่งเซิร์ฟเวอร์)',
                'case':'CASE_1_DPT_CLIENT','found':False,'message':ERROR_LABELS.get(payload['error'],'Chrome ผู้ใช้ยังตรวจ DPT ไม่สำเร็จ กรุณาดูหน้า DPT ที่เปิดไว้'),
                'dpt':{'zone_code':None,'zone_color':None,'routing':{'source_transport':'client_browser','server_verified':False}}}
    if set(payload)-{'ok','page'}:raise ValueError('unexpected browser result fields')
    p=payload.get('page')
    if not isinstance(p,dict) or set(p)-set(PAGE_LIMITS):raise ValueError('invalid browser page fields')
    if any(not isinstance(v,str) or len(v)>PAGE_LIMITS[k] for k,v in p.items()):raise ValueError('invalid browser page values')
    page={k:p.get(k,'').strip() for k in ('plan_name','landuse_name','area_text','color','effective_date')}
    if 'ผังเมืองรวม' not in page['plan_name'] or not page['area_text']:raise ValueError('DPT area and plan identity required')
    url=p.get('symbol_url',''); data=p.get('symbol_data','')
    if url and not is_dpt_usecode_url(url):raise ValueError('invalid DPT symbol source')
    if data:
        symbol=decode_dpt_symbol(data,url)
        if not symbol:raise ValueError('invalid DPT symbol')
        page['symbol']=symbol
    identity=merge_identity({},page,allow_legend_candidate=False)
    identity['routing'].update(source_transport='client_browser',server_verified=False)
    found=complete(identity)
    message='อ่านสีและหมายเลขจากหน้า DPT บน Chrome ผู้ใช้แล้ว (ยังไม่ได้ยืนยันฝั่งเซิร์ฟเวอร์)' if found else 'ผล DPT บน Chrome ผู้ใช้ยังมีสีหรือหมายเลขไม่ครบ หรือไม่สอดคล้องกัน'
    return {'success':True,'provider':'dpt','source':'DPT ผ่าน Chrome ผู้ใช้ (ไม่ได้ยืนยันฝั่งเซิร์ฟเวอร์)',
            'case':'CASE_1_DPT_CLIENT','found':found,'message':message,'dpt':identity}
