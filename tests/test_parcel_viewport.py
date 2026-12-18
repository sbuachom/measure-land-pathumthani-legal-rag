import unittest,tempfile,os,json,sqlite3,struct
from pathlib import Path
from unittest.mock import patch
from shapely.geometry import box
from legal_rag.parcels import viewport,status,decode_gpkg
from selenium_dpt_server import app
class ParcelViewport(unittest.TestCase):
    def test_geometry_only_and_bounds(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'PARCEL_LAYER_DIR':d}):
            f=Path(d);p=f/'test.gpkg';g=box(100.60,13.98,100.6003,13.9803)
            blob=b'GP'+bytes([0,1])+struct.pack('<i',4326)+g.wkb
            with sqlite3.connect(p) as db:
                db.execute('create table parcels (fid integer primary key,geom blob, secret text)')
                db.execute('create virtual table rtree_parcels_geom using rtree(id,minx,maxx,miny,maxy)')
                db.execute('insert into parcels values(1,?,?)',(blob,'not exposed'))
                db.execute('insert into rtree_parcels_geom values(1,100.60,100.6003,13.98,13.9803)')
            (f/'parcel-manifest.json').write_text(json.dumps({'data_kind':'user_supplied_parcel_boundary_geometry_only','crs':'EPSG:4326','layers':[{'id':'test','file':'test.gpkg','count':1,'bounds':[100.60,13.98,100.6003,13.9803],'source_label':'test geometry'}]}))
            self.assertEqual(status()['count'],1)
            r=viewport(100.599,13.979,100.601,13.981)
            self.assertEqual(len(r['features']),1);self.assertNotIn('secret',json.dumps(r));self.assertEqual(r['features'][0]['properties'],{'source_label':'test geometry'})
            self.assertEqual(viewport(100.61,13.99,100.62,14.0)['features'],[])
            self.assertTrue(viewport(100,13,101,14)['zoom_required'])
            self.assertEqual(app.test_client().get('/api/v1/parcels/viewport?west=bad').status_code,422)
if __name__=='__main__':unittest.main()
