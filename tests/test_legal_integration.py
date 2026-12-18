import unittest
from unittest.mock import patch
from copy import deepcopy
from legal_rag.integration import assess,validate_polygon,CASES,ENGINE
from legal_rag.engine import LegalEngine
from selenium_dpt_server import app,JOBS,JOB_INPUTS,parse_dpt_appdata
G={'type':'Polygon','coordinates':[[[100.5,14.0],[100.502,14.0],[100.502,14.002],[100.5,14.002],[100.5,14.0]]]}
class Tests(unittest.TestCase):
    def setUp(self):
        app.config['TESTING']=True
        self.c=app.test_client()
        JOBS.clear();JOB_INPUTS.clear()
    def post(self,data):return self.c.post('/api/v1/legal/assess',json=data)
    def test_demo100(self):
        for c in CASES.values():
            with self.subTest(c=c['case_id']):
                r=self.post({'mode':'demo','case_id':c['case_id']})
                self.assertEqual(r.status_code,200)
                self.assertEqual({x['use']:x['status'] for x in r.json['results']},c['expected'])
                self.assertTrue(r.json['synthetic'])
    def test_health_and_cases(self):
        self.assertEqual(len(self.c.get('/api/v1/legal/cases').json),100)
        self.assertEqual(self.c.get('/health').status_code,200)
        self.assertEqual(self.c.get('/api/v1/legal/health').json['status'],'pdf_rag_ready')
    def test_real_never_passes_with_no_overlay(self):
        r=self.post({'mode':'actual','geometry':G,'road_width_m':12})
        self.assertEqual(r.status_code,200);self.assertFalse(r.json['synthetic'])
        self.assertTrue(all(a['status']=='needs_info' for a in r.json['results']))
    def test_invalid_bowtie(self):
        geo=deepcopy(G);geo['coordinates'][0]=[[100.5,14],[100.502,14.002],[100.502,14],[100.5,14.002],[100.5,14]]
        self.assertEqual(self.post({'mode':'actual','geometry':geo}).status_code,422)
    def test_unclosed(self):
        geo=deepcopy(G);geo['coordinates'][0].pop()
        self.assertEqual(self.post({'mode':'actual','geometry':geo}).status_code,422)
    def test_wrong_mode_and_fields(self):
        self.assertEqual(self.post({'mode':'other'}).status_code,422)
        self.assertEqual(self.post({'mode':'demo','case_id':'DEMO-PT-001','geometry':G}).status_code,422)
        self.assertEqual(self.post({'mode':'actual','geometry':G,'case_id':'DEMO-PT-001'}).status_code,422)
    def test_missing_road(self):
        r=self.post({'mode':'demo','case_id':'DEMO-PT-001','road_width_m':None})
        self.assertTrue(all(x['status']=='needs_info' for x in r.json['results']))
    def test_invalid_http(self):
        self.assertEqual(self.c.post('/api/v1/legal/assess',data='{',content_type='application/json').status_code,400)
        self.assertEqual(self.c.post('/api/v1/legal/assess',data='{}',content_type='text/plain').status_code,415)
        self.assertEqual(self.c.post('/api/v1/legal/assess',data='x'*65537,content_type='application/json').status_code,413)
    def test_dpt_job_context_and_retrieval(self):
        with patch('selenium_dpt_server.threading.Thread') as th:
            r=self.c.post('/open-dpt',json={'lat':14.001,'lng':100.501,'geometry':G})
            self.assertEqual(r.status_code,200);job=r.json['job_id'];th.return_value.start.assert_called_once()
        # Explicit synthetic DPT response used only to test contract, not legal claims.
        from legal_rag.zoning import zoning_identity
        JOBS[job]={'status':'done','result':{'provider':'dpt','case':'CASE_1_DPT','found':True,'dpt':zoning_identity('ผังเมืองรวมจังหวัดปทุมธานี พ.ศ. 2558','2.1','สีม่วง')}}
        r=self.post({'mode':'actual','geometry':G,'dpt_job_id':job,'analysis_date':'2026-12-18'})
        self.assertEqual(r.status_code,200);self.assertTrue(r.json['dpt_context'])
        self.assertTrue(r.json['results'][0]['evidence'])
        self.assertEqual(r.json['results'][0]['screening_status'],'prohibition_candidate')
        self.assertTrue(all(a['status']=='needs_info' for a in r.json['results']))
    def test_stale_or_outside_dpt(self):
        _,fingerprint,_=validate_polygon(G)
        JOBS['stale']={'status':'done','result':{'provider':'dpt','case':'CASE_1_DPT','dpt':{'allowed_desc':'sample บ้านเดี่ยว'}}}
        for meta in [{'geometry_hash':'wrong','point':{'lat':14.001,'lng':100.501}},{'geometry_hash':fingerprint,'point':{'lat':15,'lng':101}}]:
            JOB_INPUTS['stale']=meta
            r=self.post({'mode':'actual','geometry':G,'dpt_job_id':'stale'})
            self.assertIsNone(r.json['dpt_context'])
    def test_legacy_dpt_endpoint(self):
        with patch('selenium_dpt_server.threading.Thread'):
            r=self.c.post('/open-dpt',json={'lat':14.0,'lng':100.5})
            self.assertEqual(r.status_code,200)
            j=self.c.get('/job-status/'+r.json['job_id'])
            self.assertEqual(j.json['status'],'running')
    def test_expired_evidence_and_llm_reject(self):
        r=self.post({'mode':'demo','case_id':'DEMO-PT-001'})
        self.assertTrue(all('2025-DEMO' in z['evidence'][0]['id'] for a in r.json['results'] for z in a['zones']))
        bad=LegalEngine(extractor=lambda _: {'quote':'fabricated'})
        out=bad.assess(CASES['DEMO-PT-001'])
        self.assertTrue(all(a['status']=='needs_info' for a in out['results']))
    def test_conflict(self):
        corpus=deepcopy(ENGINE.rows);extra=deepcopy(corpus[0]);extra['id']='conflict';extra['effect']='prohibited';corpus.append(extra)
        out=LegalEngine(corpus=corpus).assess(CASES['DEMO-PT-001'])
        self.assertEqual(out['results'][0]['status'],'needs_info')
    def test_demo_alternative_and_multizone(self):
        r=self.post({'mode':'demo','case_id':'DEMO-PT-007'})
        self.assertEqual(r.json['alternatives'][0]['status'],'eligible')
        r=self.post({'mode':'demo','case_id':'DEMO-PT-008'})
        self.assertEqual(len(r.json['results'][0]['zones']),2)
if __name__=='__main__':unittest.main()
