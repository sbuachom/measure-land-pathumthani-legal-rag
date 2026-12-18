import unittest
from legal_rag.zoning import zoning_identity,normalize_code,explicit_color
from legal_rag.dpt_identity import merge_identity,parse_dpt_appdata,complete
from legal_rag.integration import actual_assess,validate_polygon
from datetime import date
from legal_rag.pdf_rag import evaluate_pdf
TKL='ผังเมืองรวมเมืองท่าโขลง - คลองหลวง - รังสิต จังหวัดปทุมธานี'
class DptHotfix(unittest.TestCase):
 def test_reported_zone_3_9_with_matching_plan(self):
  # Regression fixture reflecting screenshot code; not a live DPT result.
  ctx=merge_identity({'code':'3.9','plan_name':TKL},{})
  self.assertEqual(ctx['zone_color'],'สีแดง')
  self.assertIn('candidate',ctx['routing']['color_source'])
  self.assertIn('PT_TKL_AMEND_2565',ctx['routing']['color_evidence_pdf'])
  self.assertTrue(complete(ctx))
  self.assertEqual(evaluate_pdf(ctx,'detached',date(2026,12,18))['screening_status'],'unknown')
 def test_code_alone_no_guess(self):
  self.assertFalse(complete(merge_identity({'code':'3.9'},{})))
 def test_wrong_plan_no_guess(self):
  self.assertFalse(complete(merge_identity({'code':'3.9','plan_name':'ผังเมืองรวมจังหวัดปทุมธานี'},{})))
 def test_nested_and_case_insensitive(self):
  raw={'Data':{'Result':{'DATA':[{'planName':TKL,'name':'๓.๙','color_name':'แดง'}]}},'data2':[{'NAME':'9.1','COLOR':'น้ำเงิน','PLAN_NAME':TKL,'SECRET':'NO'}]}
  self.assertEqual(parse_dpt_appdata(raw)['color'],'สีแดง')
  self.assertNotIn('SECRET',str(parse_dpt_appdata(raw)))
  self.assertEqual(merge_identity(parse_dpt_appdata(raw),{})['zone_code'],'3.9')
 def test_multiple_areas_rejected(self):
  self.assertTrue(parse_dpt_appdata({'data':[{'NAME':'3.9','PLAN_NAME':TKL},{'NAME':'3.10','PLAN_NAME':TKL}]}).get('ambiguous'))
 def test_conflict(self):
  self.assertFalse(complete(merge_identity({'code':'3.9','plan_name':TKL,'color':'ส้ม'},{})))
  self.assertFalse(complete(merge_identity({'code':'3.9','plan_name':TKL},{'area_text':'บริเวณ : 3.10'})))
 def test_plain_and_thai_digits(self):
  self.assertEqual(explicit_color('แดง'),'สีแดง')
  self.assertEqual(normalize_code('บริเวณ : ๒.๖ / ๑'),'2.6/1')
 def test_unknown_plan_edition(self):
  self.assertFalse(complete(merge_identity({'code':'3.9','plan_name':TKL+' พ.ศ. 2570'},{})))
 def test_legal_not_false_positive(self):
  geom={'type':'Polygon','coordinates':[[[100.606,13.985],[100.609,13.985],[100.609,13.987],[100.606,13.987],[100.606,13.985]]]}
  _,h,_=validate_polygon(geom)
  ctx=merge_identity({'code':'3.9','plan_name':TKL},{})
  out=actual_assess({'mode':'actual','geometry':geom,'dpt_job_id':'test','analysis_date':'2026-12-18'},{'test':{'status':'done','result':{'provider':'dpt','case':'CASE_1_DPT','found':True,'dpt':ctx}}},{'test':{'geometry_hash':h,'point':{'lat':13.986107,'lng':100.607325}}})
  self.assertEqual(out['dpt_context']['zone_color'],'สีแดง')
  self.assertTrue(all(r['parcel_legal_developable_pct'] is None for r in out['results']))
if __name__=='__main__':unittest.main()
class ManualReview(unittest.TestCase):
 def test_manual_unverified(self):
  from legal_rag.integration import assess
  geom={'type':'Polygon','coordinates':[[[100.606,13.985],[100.609,13.985],[100.609,13.987],[100.606,13.987],[100.606,13.985]]]}
  out=assess({'mode':'manual_review','geometry':geom,'plan_name':TKL,'zone_code':'3.9','zone_color':'สีแดง','analysis_date':'2026-12-18'},{},{})
  self.assertEqual(out['dpt_context']['source'],'manual_unverified')
  self.assertTrue(all(r['parcel_legal_developable_pct'] is None for r in out['results']))
