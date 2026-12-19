"""Evidence-first development dashboard. No LLM-generated numeric legal limits."""
import math
from .pdf_rag import match_evidence, DOCS, PLAN_DOCS

EARTH_RADIUS_M=6378137.0  # same sphere used by Turf 6 area in the drawing UI
USES={'detached':'บ้านเดี่ยว','semi_detached':'บ้านแฝด','townhouse':'บ้านแถว'}

def polygon_area(ring):
    """Spherical area, same convention as Turf.area. Not a surveyed title area."""
    pts=ring[:-1]
    return abs(sum(math.radians(pts[(i+1)%len(pts)][0]-pts[(i-1)%len(pts)][0])*
                   math.sin(math.radians(p[1])) for i,p in enumerate(pts)))*EARTH_RADIUS_M**2/2

def thai_area(area):
    # Round to 0.01 sq wa before carrying across units.
    hundredths=round(area/4*100)
    rai,rem=divmod(hundredths,40000)
    ngan,rem=divmod(rem,10000)
    return {'rai':rai,'ngan':ngan,'sq_wa':rem/100}

def geometry_metrics(geom):
    if not geom:return None
    ring=geom['coordinates'][0]; pts=ring[:-1]
    lon=sum(p[0] for p in pts)/len(pts); lat=sum(p[1] for p in pts)/len(pts)
    def distance(a,b):
        a1,b1=map(math.radians,a); a2,b2=map(math.radians,b)
        h=math.sin((b2-b1)/2)**2+math.cos(b1)*math.cos(b2)*math.sin((a2-a1)/2)**2
        return round(6371008.8*2*math.asin(math.sqrt(min(1,h))),2)
    west,east=min(x for x,y in pts),max(x for x,y in pts)
    south,north=min(y for x,y in pts),max(y for x,y in pts)
    return {'center':{'lat':round(lat,6),'lng':round(lon,6)},'center_method':'mean_of_vertices (Turf centroid)',
            'extent_ew_m':distance((west,lat),(east,lat)),
            'extent_ns_m':distance((lon,south),(lon,north)),
            'edge_lengths_m':[distance(a,b) for a,b in zip(ring,ring[1:])],
            'geometry':geom,'method':'approximate from drawn polygon; not cadastral survey'}

def validate_facts(raw):
    if raw is None:raw={}
    allowed={'housing_type','road_name','road_source','station_name','rail_distance_m','rail_distance_method',
             'frontage_m','plot_area_wa','plot_width_m','plot_depth_m'}
    if not isinstance(raw,dict) or set(raw)-allowed:raise ValueError('invalid summary_facts')
    out={'housing_type':raw.get('housing_type','detached')}
    if out['housing_type'] not in USES:raise ValueError('invalid housing_type')
    for key in ('road_name','road_source','station_name'):
        val=raw.get(key)
        if val is not None and (not isinstance(val,str) or len(val)>200):raise ValueError('invalid '+key)
        out[key]=val.strip() or None if val else None
    out['rail_distance_method']=raw.get('rail_distance_method')
    if out['rail_distance_method'] not in (None,'straight_line','travel_route','document','unknown'):raise ValueError('invalid rail_distance_method')
    for key,lo,hi in [('rail_distance_m',0,1000000),('frontage_m',0.01,100000),('plot_area_wa',0.01,10000000),('plot_width_m',0.01,100000),('plot_depth_m',0.01,100000)]:
        val=raw.get(key)
        if val is not None and (type(val) not in (int,float) or not math.isfinite(val) or not lo<=val<=hi):
            raise ValueError('invalid '+key)
        out[key]=val
    if out['rail_distance_m'] is not None and (not out['station_name'] or out['rail_distance_method'] in (None,'unknown')):
        raise ValueError('ระบุชื่อสถานีและวิธีวัดระยะทางรถไฟฟ้าด้วย')
    return out

def build_summary(result,facts,road_width_m=None,geometry=None):
    """Server-produced summary of one result. Unverified legal caps remain null.
    All scenario outputs are capacity by arithmetic, not permitted development.
    """
    f=validate_facts(facts); use=f['housing_type']; area=result['estimated_area_m2']
    row=next((r for r in result['results'] if r['use']==use),{})
    status=row.get('screening_status','unknown')
    evs={e['id']:e for e in row.get('evidence',[])}
    conditions=[{'text':c['text'],'evidence':evs[c['citation_id']]} for c in row.get('conditions',[]) if c.get('citation_id') in evs]
    percentages=[dict(p,evidence=evs[p['citation_id']]) for p in row.get('percentages',[]) if p.get('citation_id') in evs]
    layout=result.get('layout_scenario') or {}
    scenario={'status':'not_available','saleable_m2':None,'saleable_pct':None,'units':None,'unit_area_m2':None,
              'park_m2':None,'nonpark_m2':None,'formula':None,'evidence':None}
    if layout.get('status')=='illustrative_only':
        scenario.update(status='illustrative_only',saleable_m2=layout['theoretical_saleable_m2'],
                        saleable_pct=layout['theoretical_saleable_pct'],park_m2=layout['park_m2'],
                        nonpark_m2=layout['nonpark_m2'],formula=layout['formula'],evidence=layout['evidence'])
        if f['plot_area_wa'] is not None:
            # Use the unrounded underlying area budget to avoid rounding up an extra lot.
            exact=(area-layout['nonpark_m2'])/(1+layout['assumed_park_ratio_on_saleable'])
            scenario.update(units=math.floor(exact/(f['plot_area_wa']*4)),unit_area_m2=f['plot_area_wa']*4)
    # If the original zoning text flags a prohibition, do not promote a saleable scenario.
    if status=='prohibition_candidate':
        scenario.update(status='blocked_by_candidate',saleable_m2=None,saleable_pct=None,units=None,park_m2=None)
    # Original edition checks.  Not current-law determinations; clause 17 area/count
    # bands are conservatively screened using the stricter band, not inferred as a legal unit cap.
    road_check={'status':'unknown','required_width_m':None,'required_carriageway_m':None,'evidence':[]}
    lot_check={'status':'unknown','minimum_area_wa':None,'minimum_dimension_m':None,'evidence':None}
    if result['date']>='2009-04-27':
        bounds=[(99,19,8,6),(299,50,12,8),(499,100,16,12),(None,None,18,12)]
        needles=['เนื้อที่ ต่ำกว่า 19 ไร่ ต้องมีความกว้างของเขตทางไม่ต่ำกว่า 8.00 เมตร โดยมีความกว้างของผิวจราจร ไม่ต่ำกว่า 6.00 เมตร',
                 'เนื้อที่ 19 - 50 ไร่ ต้องมีความกว้างของเขตทางไม่ต่ำกว่า 12.00 เมตร โดยมีความกว้างของ ผิวจราจรไม่ต่ำกว่า 8.00 เมตร',
                 'เนื้อที่เกินกว่า 50 ไร่ แต่ไม่เกิน 100 ไร่ ต้องมีความกว้างของเขตทางไม่ต่ำกว่า 16.00 เมตร โดยมีความกว้างของผิวจราจรไม่ต่ำกว่า 12.00 เมตร',
                 'เนื้อที่มากกว่า 100 ไร่ขึ้นไป ต้องมีความกว้างของเขตทางไม่ต่ำกว่า 18.00 เมตร โดยมีความกว้าง ของผิวจราจรไม่ต่ำกว่า 12.00 เมตร']
        refs=[match_evidence('PT_SUBDIVISION_2552',17,n) for n in needles]
        entrance=match_evidence('PT_SUBDIVISION_2552',18,'ต้องมีความกว้างของเขตทางไม่น้อยกว่าเกณฑ์กำหนดตามข้อ 17')
        if all(refs) and entrance:
            rai=area/1600
            ai=0 if rai<19 else 1 if rai<=50 else 2 if rai<=100 else 3
            n=scenario['units']
            ni=0 if n is None or n<=99 else 1 if n<=299 else 2 if n<=499 else 3
            idx=max(ai,ni); _,_,w,cw=bounds[idx]
            road_check.update(required_width_m=w,required_carriageway_m=cw,area_band_rai=rai,scenario_units=n,
                status='missing_width' if road_width_m is None else 'below_original_screen' if road_width_m<w else 'meets_original_width_only',
                evidence=[refs[idx],entrance],method='stricter area/count band (provisional); no determination of servitude exceptions')
        spec={'detached':('บ้านเดี่ยว',50,10),'semi_detached':('บ้านแฝด',35,8),'townhouse':('บ้านแถว',16,4)}[use]
        e=match_evidence('PT_SUBDIVISION_2552',9,'ไม่ต่ำกว่า '+str(spec[1])+' ตารางวา')
        if e:
            min_wa,dim=spec[1:]
            dims=[f['plot_width_m'],f['plot_depth_m']]
            # For detached use do not certify whether an exception applies; display primary
            # and alternative threshold, and require both dimensions for a conservative check.
            lot_check.update(minimum_area_wa=min_wa,minimum_dimension_m=dim,evidence=e,
                             alternate_area_wa=60 if use=='detached' else None)
            pa=f['plot_area_wa']; width=f['plot_width_m']
            if pa is not None:
                if pa<min_wa:lot_check['status']='below_original_screen'
                elif use=='detached':
                    if all(x is not None for x in dims):
                        lot_check['status']='meets_original_size_only' if min(dims)>=dim else 'review_detached_dimension_exception' if pa>=60 else 'below_original_screen'
                elif width is not None:
                    lot_check['status']='meets_original_size_only' if width>=dim else 'below_original_screen'
    # FAR/OSR/bonus/GFA have no validated structured extraction in this corpus.
    # Do not translate open-space percentage or zone quota into FAR/OSR or parcel cap.
    caps={k:None for k in ('far','osr_pct','max_gfa_m2','bonus_far_pct','bonus_gfa_m2','total_gfa_m2','legal_developable_pct','legal_max_units')}
    # Separate targeted FAR/OSR search in the exact routed clause. A mention
    # is only a review lead, not a numeric rule or current-law certification.
    metric_evidence=[]
    ctx=result.get('dpt_context') or {}; routing=ctx.get('routing') or {}
    doc=PLAN_DOCS.get(routing.get('plan_id')); n=routing.get('clause_candidate')
    terms=('อัตราส่วนพื้นที่อาคารรวม','อัตราส่วนของพื้นที่อาคารรวม','อัตราส่วนพื้นที่ว่าง','พื้นที่อาคารรวมต่อพื้นที่ดิน','FAR','OSR')
    if doc and n and routing.get('edition_matches_original') and not routing.get('legend_conflict') and DOCS[doc].get('published','9999')<=result['date']:
        for term in terms:
            item=match_evidence(doc,n,term)
            if item and item['id'] not in {e['id'] for e in metric_evidence}:metric_evidence.append(item)
    overlay=result.get('gis_overlay')
    zoning_overlay=None
    if overlay:
        zoning_overlay={'status':overlay['status'],'coverage_pct':overlay['coverage_pct'],
            'synthetic':overlay.get('synthetic',False),'unverified_import':overlay.get('unverified_import',False),
            'source_label':overlay['dataset']['source_label'],
            'zones':[{'zone_color':z['zone_color'],'zone_code':z['zone_code'],'share_pct':z['share_pct']} for z in overlay['zones']]}
    return {'version':2,'zoning_overlay':zoning_overlay,'site':{'area_m2':area,'thai_area':thai_area(area),'geometry':geometry_metrics(geometry),
                 'road_width_m':road_width_m,**f,'fact_source':'user_entered_unverified','hypothetical':bool(result.get('hypothetical_site'))},
            'zoning':result.get('dpt_context'),'selected_use':use,'selected_use_label':USES[use],
            'screening_status':status,'legal_status':'needs_info','reason':row.get('reason'),
            'housing_options':[{'use':r['use'],'label':r['label'],'screening_status':r.get('screening_status','unknown')} for r in result['results']],
            'legal_metrics':caps,'metric_evidence':metric_evidence,'legal_metric_reason':'ยังไม่มีค่า FAR/OSR/Bonus หรือเพดานพื้นที่/จำนวนบ้านที่ผ่านการยืนยันฉบับกฎหมายและการใช้กับแปลงนี้',
            'percentages':percentages,'conditions':conditions,'road_check':road_check,'lot_check':lot_check,
            'scenario':scenario,'missing':result.get('missing',[]),'warning':result['warning']}
