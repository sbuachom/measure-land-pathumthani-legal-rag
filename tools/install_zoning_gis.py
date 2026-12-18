"""Install normalized, operator-reviewed zoning GeoJSON (not parcel boundaries)."""
import argparse, json, hashlib, os, shutil
from pathlib import Path
from datetime import date
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from legal_rag.gis import ZoneDataset, _source, MAX_DATA_BYTES
def main():
    p=argparse.ArgumentParser()
    p.add_argument('geojson',type=Path);p.add_argument('--dataset-id',required=True)
    p.add_argument('--source-url',required=True);p.add_argument('--data-date',required=True)
    p.add_argument('--reviewed-by',required=True);p.add_argument('--source-note',required=True)
    p.add_argument('--target',type=Path,default=Path(__file__).resolve().parents[1]/'data'/'gis')
    p.add_argument('--confirm-reviewed',action='store_true',required=True)
    a=p.parse_args()
    if a.geojson.stat().st_size>MAX_DATA_BYTES:raise ValueError('file too large')
    raw=a.geojson.read_bytes(); manifest={'dataset_id':a.dataset_id,'source_url':a.source_url,'data_date':a.data_date,
        'reviewed_by':a.reviewed_by,'source_note':a.source_note,'province':'ปทุมธานี','crs':'EPSG:4326',
        'reviewed':True,'sha256':hashlib.sha256(raw).hexdigest()}
    ds=ZoneDataset(json.loads(raw),_source(manifest),kind='reference')
    a.target.mkdir(parents=True,exist_ok=True)
    (a.target/'pathumthani.geojson.tmp').write_bytes(raw)
    (a.target/'manifest.json.tmp').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
    os.replace(a.target/'pathumthani.geojson.tmp',a.target/'pathumthani.geojson')
    os.replace(a.target/'manifest.json.tmp',a.target/'manifest.json')
    print('Installed',len(ds.geoms),'zoning features; operator-reviewed source, not a DPT certification.')
if __name__=='__main__':main()
