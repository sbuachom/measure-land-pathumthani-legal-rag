"""Synthetic observations only: these are not actual zoning coordinates."""
import unittest
from unittest.mock import patch
from selenium_dpt_server import app,JOBS,JOB_INPUTS,BROWSER_PENDING
from legal_rag.integration import point_context,validate_polygon
from test_dpt_symbol import icon,URL

GEO={'type':'Polygon','coordinates':[[[100.6,14],[100.601,14],[100.601,14.001],[100.6,14.001],[100.6,14]]]}
PLAN='ผังเมืองรวมจังหวัดปทุมธานี พ.ศ. 2558'
def sample():
    return {'ok':True,'page':{'plan_name':PLAN,'area_text':'1.1','symbol_url':URL,'symbol_data':icon([244,124,149])}}

class BrowserConnectorTests(unittest.TestCase):
    def setUp(self):
        self.client=app.test_client()
    def tearDown(self):
        JOBS.clear();JOB_INPUTS.clear();BROWSER_PENDING.clear()
    def start(self):
        with patch('selenium_dpt_server.threading.Thread') as thread:
            r=self.client.post('/open-dpt',json={'lat':14.0005,'lng':100.6005,'geometry':GEO,'transport':'client_browser'})
            self.assertEqual(r.status_code,200)
            thread.assert_not_called()
        job=r.json;return job
    def submit(self,job,result,token=None):
        return self.client.post('/api/v1/dpt-browser/complete/'+job['job_id'],json={'token':job['client_token'] if token is None else token,'result':result})
    def test_bound_success_and_token_replay(self):
        j=self.start()
        self.assertEqual(self.submit(j,sample(),token='a'*43).status_code,403)
        self.assertEqual(self.submit(j,sample(),token='ก'*43).status_code,400)
        r=self.submit(j,sample());self.assertEqual(r.status_code,200)
        self.assertTrue(r.json['found']);self.assertEqual(r.json['dpt']['zone_code'],'1.1');self.assertEqual(r.json['dpt']['zone_color'],'สีชมพู')
        self.assertFalse(r.json['dpt']['routing']['server_verified'])
        self.assertEqual(self.submit(j,sample()).status_code,403)
        g,h,_=validate_polygon(GEO)
        ctx=point_context(JOBS[j['job_id']],JOB_INPUTS[j['job_id']],h,g)
        self.assertEqual(ctx['source_transport'],'client_browser');self.assertFalse(ctx['server_verified'])
        self.assertIsNone(point_context(JOBS[j['job_id']],JOB_INPUTS[j['job_id']],'wrong',g))
    def test_incomplete_symbol_does_not_guess_from_pdf(self):
        j=self.start();s=sample();s['page'].pop('symbol_data')
        r=self.submit(j,s);self.assertEqual(r.status_code,200);self.assertFalse(r.json['found']);self.assertIsNone(r.json['dpt']['zone_color'])
    def test_failure_and_cross_origin(self):
        j=self.start();r=self.submit(j,{'ok':False,'error':'DPT_PAGE_LOAD_TIMEOUT'})
        self.assertFalse(r.json['found']);self.assertIsNone(r.json['dpt']['zone_code'])
        j=self.start();s=sample();s['page']['symbol_url']='https://example.com/symbol.png'
        self.assertEqual(self.submit(j,s).status_code,422)
    def test_invalid_fields_consumes_token(self):
        j=self.start();s=sample();s['page']['legal_rules']='forged'
        self.assertEqual(self.submit(j,s).status_code,422)
        self.assertEqual(self.submit(j,sample()).status_code,403)
    def test_color_conflict(self):
        j=self.start();s=sample();s['page']['color']='สีแดง'
        r=self.submit(j,s);self.assertEqual(r.status_code,200);self.assertFalse(r.json['found'])
