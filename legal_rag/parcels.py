"""Read-only viewport service for user-supplied, geometry-only GeoPackages.
Original DBF attributes are deliberately not consumed or exposed.
"""
from pathlib import Path
from functools import lru_cache
import json, math, os, re, sqlite3, struct
from shapely import from_wkb
from shapely.geometry import mapping, box
from shapely.errors import GEOSException

ROOT=Path(__file__).resolve().parents[1]
LIMIT=1000
SCOPE=(99.5,12.5,102,15)
def directory():return Path(os.environ.get('PARCEL_LAYER_DIR',ROOT/'data'/'parcel_layers'))
def layers():
    folder=directory()
    manifest=folder/'parcel-manifest.json'
    if not manifest.is_file():return []
    data=json.loads(manifest.read_text(encoding='utf8'))
    if data.get('data_kind')!='user_supplied_parcel_boundary_geometry_only' or data.get('crs')!='EPSG:4326':raise ValueError('invalid parcel manifest')
    valid=[]
    for layer in data['layers']:
        slug=layer['id']
        if not re.fullmatch(r'[a-z0-9-]{1,40}',slug) or layer['file']!=slug+'.gpkg':raise ValueError('invalid parcel layer')
        path=folder/layer['file']
        if path.is_file():valid.append((layer,path))
    return valid

def status():
    available=layers()
    return {'ready':bool(available),'count':sum(x['count'] for x,p in available),
            'layers':[{'id':x['id'],'source_label':x['source_label'],'count':x['count'],'excluded_count':x.get('excluded_count',0),'bounds':x['bounds'],'datum_operation':x.get('datum_operation')} for x,p in available],
            'datum_operation': ('EPSG:1304' if available and all(x.get('datum_operation')=='EPSG:1304' for x,p in available) else None),
            'warning':'ขอบเขตแปลงจากไฟล์ที่ผู้ใช้นำเข้า · ไม่ใช่ผังเมืองหรือหลักฐานกรรมสิทธิ์'}

def open_db(path):
    return sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)

def decode_gpkg(blob):
    if not isinstance(blob,bytes) or len(blob)<9 or blob[:2]!=b'GP':raise ValueError('invalid GPKG geometry')
    flags=blob[3]; envelope=(flags>>1)&7
    size={0:0,1:32,2:48,3:48,4:64}.get(envelope)
    if size is None:raise ValueError('invalid envelope')
    # GeoPackage geometry header, followed by WKB.
    geom=from_wkb(blob[8+size:])
    if geom.is_empty or geom.geom_type not in ('Polygon','MultiPolygon'):raise ValueError('invalid polygon')
    return geom

def viewport(west,south,east,north):
    b=(west,south,east,north)
    if not all(type(x) in (int,float) and math.isfinite(x) for x in b) or not -180<=west<east<=180 or not -90<=south<north<=90:
        raise ValueError('invalid viewport')
    if east-west>0.05 or north-south>0.05:
        return {'type':'FeatureCollection','features':[],'truncated':False,'zoom_required':True}
    features=[];truncated=False;region=box(*b)
    for l,path in layers():
        a=l['bounds']
        if a[2]<west or a[0]>east or a[3]<south or a[1]>north:continue
        with open_db(path) as db:
            # Do not read DBF columns, even if an operator mistakenly includes them.
            rows=db.execute('SELECT p.fid,p.geom FROM rtree_parcels_geom r JOIN parcels p ON p.fid=r.id WHERE r.maxx>=? AND r.minx<=? AND r.maxy>=? AND r.miny<=? LIMIT ?', (west,east,south,north,LIMIT+1-len(features))).fetchall()
            for fid,blob in rows:
                try:
                    g=decode_gpkg(blob)
                    if not g.intersects(region):continue
                except (ValueError,GEOSException):continue
                if len(features)>=LIMIT:truncated=True;break
                features.append({'type':'Feature','id':l['id']+':'+str(fid),'properties':{'source_label':l['source_label'], **({'datum_operation':l['datum_operation']} if l.get('datum_operation') else {})},'geometry':mapping(g)})
            if truncated:break
    return {'type':'FeatureCollection','features':features,'truncated':truncated,'zoom_required':False,
            'warning':'ข้อมูลขอบเขตที่ดินจากผู้ใช้; ไม่ใช่การรับรองกรรมสิทธิ์หรือผังสี'}
