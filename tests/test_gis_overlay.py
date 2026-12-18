import unittest,tempfile,os,json,hashlib
from pathlib import Path
from unittest.mock import patch
from legal_rag.gis import lookup,rectangle,DEMO_SOURCE,ZoneDataset,DEMO_PARCELS
from selenium_dpt_server import app
PLAN="ผังเมืองรวมจังหวัดปทุมธานี พ.ศ. 2558"
def feat(code,color,geom):return {'type':'Feature','properties':{'plan_name':PLAN,'zone_code':code,'zone_color':color},'geometry':geom}
class GIS(unittest.TestCase):
    def test_demo_single(self):
        r=lookup('demo',demo_case='single');self.assertEqual(r['status'],'single_zone');self.assertEqual(r['coverage_pct'],100);self.assertTrue(r['synthetic'])
    def test_demo_multi(self):
        r=lookup('demo',demo_case='multi');self.assertEqual(r['status'],'multiple_zones');self.assertAlmostEqual(sum(z['share_pct'] for z in r['zones']),100,places=3)
    def test_demo_gap(self):
        r=lookup('demo',demo_case='gap');self.assertEqual(r['status'],'partial');self.assertAlmostEqual(r['uncovered_pct'],50,places=2)
    def test_conflict_and_duplicate(self):
        g=rectangle(100.55,14,100.552,14.002)
        d=ZoneDataset({'type':'FeatureCollection','features':[feat('1.1','สีชมพู',g),feat('1.1','สีชมพู',g),feat('2.1','สีม่วง',g)]},DEMO_SOURCE,kind='demo')
        o=d.overlay(g,geometry_hash='test');self.assertEqual(o['status'],'conflict');self.assertEqual(o['conflict_pct'],100);self.assertEqual(o['zones'],[])
        d=ZoneDataset({'type':'FeatureCollection','features':[feat('1.1','สีชมพู',g),feat('1.1','สีชมพู',g)]},DEMO_SOURCE,kind='demo')
        self.assertEqual(d.overlay(g,geometry_hash='test')['zones'][0]['share_pct'],100)
    def test_missing_reference_and_client_injection(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'PATHUM_GIS_DIR':d}):
            c=app.test_client()
            self.assertEqual(c.post('/api/v1/legal/gis/lookup',json={'mode':'actual','geometry':DEMO_PARCELS['single']}).status_code,503)
            self.assertEqual(c.post('/api/v1/legal/gis/lookup',json={'mode':'actual','geometry':DEMO_PARCELS['single'],'dataset':{}}).status_code,422)
    def test_multi_rag_no_single_conclusion(self):
        r=app.test_client().post('/api/v1/legal/assess',json={'mode':'gis_demo','gis_demo_case':'multi','analysis_date':'2026-12-19'})
        self.assertEqual(r.status_code,200);j=r.json;self.assertTrue(j['hypothetical_site']);self.assertIsNone(j['dpt_context']);self.assertEqual(len(j['zone_assessments']),2)
        self.assertTrue(all(r['status']=='needs_info' and r['screening_status']=='unknown' for r in j['results']))
        self.assertIsNone(j['layout_scenario'])
    def test_import_parcel_binding(self):
        c=app.test_client();g=DEMO_PARCELS['single']; ds={'type':'FeatureCollection','features':[feat('1.1','สีชมพู',g)]}
        r=c.post('/api/v1/legal/gis/lookup',json={'mode':'import','geometry':g,'dataset':ds,'source_label':'test'});self.assertEqual(r.status_code,200)
        self.assertTrue(r.json['unverified_import']); token=r.json['lookup_id']
        r=c.post('/api/v1/legal/assess',json={'mode':'gis_import','geometry':DEMO_PARCELS['multi'],'lookup_id':token});self.assertEqual(r.status_code,422)
        r=c.post('/api/v1/legal/assess',json={'mode':'gis_import','geometry':g,'lookup_id':token});self.assertEqual(r.status_code,200);self.assertTrue(r.json['gis_overlay']['unverified_import'])
    def test_reference_manifest_hash_and_no_demo_promotion(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'PATHUM_GIS_DIR':d}):
            folder=Path(d);g=DEMO_PARCELS['single']
            raw=json.dumps({'type':'FeatureCollection','features':[feat('1.1','สีชมพู',g)]}).encode()
            (folder/'pathumthani.geojson').write_bytes(raw)
            m={'dataset_id':'unit-test','source_url':'https://example.com/test','data_date':'2025-01-01','reviewed_by':'unit test',
               'source_note':'TEST ONLY','sha256':hashlib.sha256(raw).hexdigest(),'province':'ปทุมธานี','crs':'EPSG:4326','reviewed':True}
            (folder/'manifest.json').write_text(json.dumps(m))
            self.assertEqual(lookup('actual',g)['status'],'single_zone')
            m['sha256']='bad';(folder/'manifest.json').write_text(json.dumps(m))
            self.assertEqual(app.test_client().get('/api/v1/legal/gis/status').json['status'],'not_ready')
            with self.assertRaises(ValueError):ZoneDataset({'type':'FeatureCollection','synthetic':True,'features':[feat('1.1','สีชมพู',g)]},m,kind='reference')
if __name__=='__main__':unittest.main()
