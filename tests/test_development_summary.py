"""API, evidence, geometry, and scenario regression tests using local legal PDFs."""
import math,unittest
from legal_rag.integration import assess,validate_polygon
from legal_rag.development_summary import thai_area,polygon_area
from selenium_dpt_server import app

G={'type':'Polygon','coordinates':[[[100.615,13.972],[100.617,13.972],[100.617,13.974],[100.615,13.974],[100.615,13.972]]]}
DATE='2026-12-18'
def demo(**kw):
    return {'mode':'pdf_demo','case_id':'nongsuea-green','analysis_date':DATE,**kw}
class SummaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.client=app.test_client()
    def post(self,body):return self.client.post('/api/v1/legal/assess',json=body)
    def summary(self,body):
        r=self.post(body);self.assertEqual(r.status_code,200,r.json);return r.json['development_summary']
    def test_exact_area_and_units_rounding(self):
        # 38,118.95 m² = 23 rai 3 ngan 29.74 sq wa; area conversion only, not the pictured site.
        self.assertEqual(thai_area(38118.95),{'rai':23,'ngan':3,'sq_wa':29.74})
        self.assertEqual(thai_area(1599.999),{'rai':1,'ngan':0,'sq_wa':0})
        geom,h,a=validate_polygon(G)
        self.assertAlmostEqual(a,polygon_area(geom['coordinates'][0]),places=2)
    def test_actual_no_dpt_no_legal_limits(self):
        s=self.summary({'mode':'actual','geometry':G,'analysis_date':DATE})
        self.assertEqual(s['screening_status'],'unknown')
        self.assertIsNone(s['zoning'])
        self.assertTrue(all(v is None for v in s['legal_metrics'].values()))
        self.assertIsNone(s['scenario']['units'])
        self.assertEqual(s['site']['geometry']['center'],{'lat':13.973,'lng':100.616})
        self.assertGreater(s['site']['geometry']['extent_ew_m'],200)
        self.assertEqual(len(s['site']['geometry']['edge_lengths_m']),4)
    def test_scenario_math_and_source(self):
        s=self.summary(demo(layout_nonpark_m2=4000,road_width_m=8,summary_facts={'plot_area_wa':60,'plot_width_m':12,'plot_depth_m':20,'road_name':'ถนนตัวอย่าง','road_source':'สมมติ','station_name':'สถานีตัวอย่าง','rail_distance_m':3000,'rail_distance_method':'straight_line'}))
        self.assertTrue(s['site']['hypothetical'])
        self.assertEqual(s['scenario']['saleable_m2'],11428.57)
        self.assertEqual(s['scenario']['saleable_pct'],71.43)
        self.assertEqual(s['scenario']['units'],47)
        self.assertEqual(s['scenario']['park_m2'],571.43)
        self.assertEqual(s['scenario']['evidence']['clause'],'34')
        self.assertEqual(s['road_check']['required_width_m'],8)
        self.assertEqual(s['road_check']['status'],'meets_original_width_only')
        self.assertEqual(s['lot_check']['status'],'meets_original_size_only')
        self.assertEqual(s['site']['rail_distance_m'],3000)
        self.assertTrue(all(v is None for v in s['legal_metrics'].values()))
    def test_large_site_uses_area_not_arbitrary_50_units(self):
        s=self.summary({'mode':'actual','geometry':G,'analysis_date':DATE,'road_width_m':8,'layout_nonpark_m2':10000,'summary_facts':{'plot_area_wa':60}})
        self.assertGreater(s['site']['area_m2'],19*1600)
        self.assertGreater(s['scenario']['units'],50)
        self.assertEqual(s['road_check']['required_width_m'],12)
        self.assertEqual(s['road_check']['status'],'below_original_screen')
        self.assertIsNone(s['legal_metrics']['legal_max_units'])
    def test_unit_size_and_road_count_band(self):
        s=self.summary(demo(layout_nonpark_m2=4000,road_width_m=8,summary_facts={'housing_type':'townhouse','plot_area_wa':16,'plot_width_m':4}))
        self.assertGreater(s['scenario']['units'],99)
        self.assertEqual(s['road_check']['required_width_m'],12)
        self.assertEqual(s['road_check']['status'],'below_original_screen')
        self.assertTrue(any(p['value']==5 and p['denominator']=='whole_subdivision_project' for p in s['percentages']))
        self.assertIsNone(s['legal_metrics']['legal_developable_pct'])
    def test_no_capacity_if_prohibition_candidate(self):
        s=self.summary(demo(case_id='province-purple',layout_nonpark_m2=4000,summary_facts={'plot_area_wa':60}))
        self.assertEqual(s['screening_status'],'prohibition_candidate')
        self.assertIsNone(s['scenario']['saleable_m2'])
        self.assertIsNone(s['scenario']['units'])
    def test_wrong_or_missing_fields(self):
        for raw in [{'plot_area_wa':0},{'plot_area_wa':True},{'rail_distance_m':200},{'rail_distance_m':1,'station_name':'X','rail_distance_method':'unknown'},{'far':3},{'housing_type':'office'},{'road_name':1}]:
            with self.subTest(raw=raw):self.assertEqual(self.post(demo(summary_facts=raw)).status_code,422)
        self.assertEqual(self.post(demo(layout_nonpark_m2=16001)).status_code,422)
    def test_manual_is_unverified(self):
        s=self.summary({'mode':'manual_review','geometry':G,'plan_name':'ผังเมืองรวมจังหวัดปทุมธานี พ.ศ. 2558','zone_code':'1.1','zone_color':'สีชมพู','analysis_date':DATE,'road_width_m':12})
        self.assertEqual(s['zoning']['source'],'manual_unverified')
        self.assertEqual(s['legal_status'],'needs_info')
    def test_empty_geometry_demo_and_zero_budget(self):
        s=self.summary(demo(layout_nonpark_m2=16000,summary_facts={'plot_area_wa':50}))
        self.assertIsNone(s['site']['geometry'])
        self.assertEqual(s['scenario']['saleable_m2'],0)
        self.assertEqual(s['scenario']['units'],0)
if __name__=='__main__':unittest.main()
