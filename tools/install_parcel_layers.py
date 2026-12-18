"""Install geometry-only archives privately (never commit the data directory)."""
import argparse, gzip, hashlib, json, os, re, shutil, sqlite3, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path,help='directory containing parcel-manifest.json and *.gpkg.gz')
    parser.add_argument('--target',type=Path,default=ROOT/'data'/'parcel_layers')
    args=parser.parse_args()
    manifest=json.loads((args.source/'parcel-manifest.json').read_text(encoding='utf8'))
    if manifest.get('data_kind')!='user_supplied_parcel_boundary_geometry_only' or manifest.get('crs')!='EPSG:4326':
        raise ValueError('invalid geometry-only manifest')
    args.target.mkdir(parents=True,exist_ok=True)
    installed=[]
    for layer in manifest['layers']:
        slug=layer['id']
        if not re.fullmatch(r'[a-z0-9-]{1,40}',slug) or layer['archive']!=slug+'.gpkg.gz' or layer['file']!=slug+'.gpkg':raise ValueError('invalid layer path')
        src=args.source/layer['archive']; target=args.target/layer['file']
        if not src.exists():print('SKIP missing',src.name);continue
        h=hashlib.sha256()
        with tempfile.NamedTemporaryFile(dir=args.target,suffix='.tmp',delete=False) as temp:
            tmp=Path(temp.name)
            try:
                size=0
                with gzip.open(src,'rb') as z:
                    while chunk:=z.read(1024*1024):
                        size+=len(chunk)
                        if size>512*1024*1024:raise ValueError('layer exceeds allowed unpacked size')
                        h.update(chunk);temp.write(chunk)
                temp.close()
                if h.hexdigest()!=layer['file_sha256']:raise ValueError('checksum mismatch '+slug)
                with sqlite3.connect(tmp.resolve().as_uri()+'?mode=ro',uri=True) as db:
                    cols=[r[1] for r in db.execute('pragma table_info(parcels)')]
                    if cols!=['fid','geom']:raise ValueError('unexpected parcel attributes')
                    if db.execute('select count(*) from rtree_parcels_geom').fetchone()[0]!=layer['count']:raise ValueError('index count mismatch')
                os.replace(tmp,target);installed.append(layer)
                print(slug,layer['count'],'features',flush=True)
            finally:tmp.unlink(missing_ok=True)
    # Include previously installed layers if present. Endpoint checks file presence.
    safe={**manifest,'layers':[l for l in manifest['layers'] if (args.target/l['file']).is_file()]}
    (args.target/'parcel-manifest.json.tmp').write_text(json.dumps(safe,ensure_ascii=False,indent=2))
    os.replace(args.target/'parcel-manifest.json.tmp',args.target/'parcel-manifest.json')
    print('Available layers:',len(safe['layers']),'geometry records:',sum(l['count'] for l in safe['layers']))
if __name__=='__main__':main()
