import argparse, pathlib, tempfile, libarchive, shapefile, subprocess, sqlite3, hashlib, gzip, shutil, json, time
from pyproj import CRS, Transformer
from pyproj.transformer import TransformerGroup
parser=argparse.ArgumentParser(description='Convert supplied land office RAR shapefiles to geometry-only WGS84 GeoPackages')
parser.add_argument('input',type=pathlib.Path)
parser.add_argument('output',type=pathlib.Path)
args=parser.parse_args(); ROOT=args.input; OUT=args.output; OUT.mkdir(parents=True,exist_ok=True)
NAMES={
 'สำนักงานที่ดินจังหวัดปทุมธานี':'pt-main','สำนักงานที่ดินจังหวัดปทุมธานี สาขาคลองหลวง':'pt-klongluang','สำนักงานที่ดินจังหวัดปทุมธานี สาขาลำลูกกา':'pt-lamlukka',
 'สำนักงานที่ดินจังหวัดนนทบุรี':'nb-main','สำนักงานที่ดินจังหวัดนนทบุรี สาขาปากเกร็ด':'nb-pakkret','สำนักงานที่ดินจังหวัดนนทบุรี สาขาบางใหญ่':'nb-bangyai','สำนักงานที่ดินจังหวัดนนทบุรี สาขาบางบัวทอง':'nb-bangbuathong',
 'สำนักงานที่ดินจังหวัดสมุทรปราการ':'sp-main','สำนักงานที่ดินจังหวัดสมุทรปราการ สาขาบางพลี':'sp-bangphli','สำนักงานที่ดินจังหวัดสมุทรปราการ สาขาพระประแดง':'sp-phrapradaeng','สำนักงานที่ดินจังหวัดสมุทรปราการ สาขาพระสมุทรเจดีย์':'sp-phrasamutchedi',
 'สำนักงานที่ดินจังหวัดสมุทรสาคร':'sk-main','สำนักงานที่ดินจังหวัดสมุทรสาคร สาขากระทุ่มแบน':'sk-krathumbaen'}
SC=(99.5,12.5,102.0,15.0)
def build(p,slug):
 start=time.monotonic()
 gz=OUT/(slug+'.gpkg.gz'); meta=OUT/(slug+'.json')
 if meta.exists() and gz.exists() and p.is_file():
  existing=json.loads(meta.read_text());
  if existing.get('source_sha256')==hashlib.sha256(p.read_bytes()).hexdigest():
   print('SKIP existing',slug,flush=True);return existing
 with tempfile.TemporaryDirectory() as d:
  tmp=pathlib.Path(d)
  with libarchive.file_reader(str(p)) as ar:
   for entry in ar:
    bn=pathlib.Path(entry.pathname).name
    if bn not in {'polygon47.shp','polygon47.shx','polygon47.prj','polygon48.shp','polygon48.shx','polygon48.prj'}:continue
    with (tmp/bn).open('wb') as f:
     for b in entry.get_blocks():f.write(b)
  count=0; gpkg=tmp/(slug+'.gpkg'); layers=[]
  for prj in sorted(tmp.glob('*.prj')):
   shp=prj.with_suffix('.shp'); shx=prj.with_suffix('.shx')
   r=shapefile.Reader(shp=str(shp),shx=str(shx))
   crs=CRS.from_wkt(prj.read_text()); epsg=crs.to_epsg()
   if epsg not in (24047,24048):raise RuntimeError((prj.name,'unexpected CRS',epsg))
   trans=TransformerGroup(crs,CRS.from_epsg(4326),always_xy=True).transformers[0]
   extent=trans.transform_bounds(*r.bbox,densify_pts=21)
   import math
   reported_extent=[x if math.isfinite(x) else None for x in extent]
   n=len(r); count+=n
   rec={'crs':f'EPSG:{epsg}','source_count':n,'extent_wgs84':reported_extent,'transform_accuracy_m':trans.accuracy}
   if epsg==24048 and all(-180<=x<=180 for x in extent) and (extent[2]<SC[0] or extent[0]>SC[2] or extent[3]<SC[1] or extent[1]>SC[3]):
    rec['excluded_whole_layer']=True;layers.append(rec);continue
   # Only shape, index, projection extracted; no DBF was ever read.
   existing=gpkg.exists()
   cmd=['ogr2ogr','-f','GPKG','-s_srs',f'EPSG:{epsg}','-t_srs','EPSG:4326','-spat_srs','EPSG:4326','-spat',*[str(x) for x in SC],
        '-nln','parcels','-nlt','PROMOTE_TO_MULTI','-select','','-skipfailures']
   if existing:cmd+=['-update','-append']
   else:cmd+=['-lco','SPATIAL_INDEX=YES']
   cmd += [str(gpkg),str(shp)]
   rr=subprocess.run(cmd,capture_output=True,text=True)
   if rr.returncode:raise RuntimeError(rr.stderr[-3000:])
   layers.append(rec)
  with sqlite3.connect(gpkg) as c:
   # A few source shapes have corrupt world-spanning bounds. Exclude those,
   # rather than changing their coordinates or drawing inaccurate parcels.
   c.execute('delete from parcels where fid in (select id from rtree_parcels_geom where minx<? or miny<? or maxx>? or maxy>?)',SC)
   c.commit()
   cols=[q[1] for q in c.execute('pragma table_info(parcels)')]
   if cols!=['fid','geom']:raise RuntimeError(('unexpected attributes',cols))
   bounds=c.execute('select min(minx),min(miny),max(maxx),max(maxy) from rtree_parcels_geom').fetchone()
   n=c.execute('select count(*) from parcels').fetchone()[0]
   if n!=c.execute('select count(*) from rtree_parcels_geom').fetchone()[0]:raise RuntimeError('geometry index count mismatch')
   if not (SC[0] <=bounds[0]<=bounds[2]<=SC[2] and SC[1]<=bounds[1]<=bounds[3]<=SC[3]):
    # Rare out-of-region individual geometry: delete and note. GPKG triggers
    # use spatial SQL functions unavailable in sqlite3, so fail closed here.
    raise RuntimeError(('out-of-region retained',bounds))
  with gpkg.open('rb') as a,gzip.open(gz,'wb',compresslevel=5) as b:shutil.copyfileobj(a,b)
  obj={'id':slug,'source_label':p.stem,'count':n,'source_count':count,'excluded_count':count-n,
       'bounds':bounds,'source_layers':layers,'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
       'file':gpkg.name,'archive':gz.name,'file_sha256':hashlib.sha256(gpkg.read_bytes()).hexdigest()}
  meta.write_text(json.dumps(obj,ensure_ascii=False,indent=2))
  print(slug,'features',n,'excluded',count-n,'gzip MB',round(gz.stat().st_size/1e6,1),'secs',round(time.monotonic()-start,1),flush=True)
  return obj
results=[]
for name,slug in NAMES.items():
 try:results.append(build(ROOT/(name+'.rar'),slug))
 except Exception as e:print('ERROR',slug,str(e),flush=True)
(OUT/'parcel-manifest.json').write_text(json.dumps({'data_kind':'user_supplied_parcel_boundary_geometry_only','crs':'EPSG:4326','layers':results},ensure_ascii=False,indent=2))
print('Total features',sum(x['count'] for x in results),'layers',len(results),flush=True)
