import unittest
from datetime import date
from legal_rag.zoning import zoning_identity,normalize_code
from legal_rag.pdf_rag import candidate,evaluate_pdf,pages,corpus_health,match_evidence
from legal_rag.integration import pdf_demo
from selenium_dpt_server import parse_dpt_appdata,app
D=date(2026,12,18)
class PDFRAG(unittest.TestCase):
 def test_dpt_allowlist(self):
  raw={'data':[{'PLAN_NAME':'ผังเมืองรวมจังหวัดปทุมธานี','NAME':'๑.๑','LANDUSE_NAME':'ชุมชน','COLOR_NAME':'สีชมพู'}],'data2':[{'PROHIBITION_DESC':'SECRET_NOT_INPUT'}]}
  out=parse_dpt_appdata(raw)
  self.assertEqual(out['code'],'๑.๑');self.assertNotIn('SECRET_NOT_INPUT',str(out));self.assertNotIn('allowed_desc',out)
 def test_prefix(self):
  self.assertEqual(normalize_code('บริเวณ : พ.๓.๓'),'3.3')
 def test_different_plan_same_number(self):
  a=zoning_identity('ผังเมืองรวมจังหวัดปทุมธานี พ.ศ. 2558','1.1')
  b=zoning_identity('ผังเมืองรวมเมืองลำลูกกา - บึงยี่โถ','1.1')
  self.assertEqual(a['zone_color'],'สีชมพู');self.assertEqual(b['zone_color'],'สีเหลือง')
 def test_mismatch(self):
  c=zoning_identity('ผังเมืองรวมจังหวัดปทุมธานี','1.1','สีม่วง')
  self.assertTrue(c['routing']['legend_conflict']);self.assertEqual(evaluate_pdf(c,'detached',D)['screening_status'],'unknown')
 def test_date_mismatch(self):
  c=zoning_identity('ผังเมืองรวมจังหวัดปทุมธานี พ.ศ. 2569','1.1','สีชมพู')
  self.assertEqual(evaluate_pdf(c,'detached',D)['screening_status'],'unknown')
 def test_nongsuea_pct(self):
  c=zoning_identity('ผังเมืองรวมเมืองหนองเสือ - คลองหลวง - ธัญบุรี จังหวัดปทุมธานี พ.ศ. 2550','5.1')
  det=candidate(c,'detached',D);town=candidate(c,'townhouse',D)
  self.assertTrue(any(x['value']==70 and x['denominator']=='permit_parcel' for x in det['percentages']))
  self.assertTrue(any(x['value']==5 and x['denominator']=='whole_subdivision_project' for x in town['percentages']))
  self.assertEqual(town['screening_status'],'conditional_candidate')
 def test_special_prohibition(self):
  c=zoning_identity('ผังเมืองรวมเมืองลำลูกกา - บึงยี่โถ จังหวัดปทุมธานี พ.ศ. 2555','6.30')
  self.assertEqual(candidate(c,'detached',D)['screening_status'],'prohibition_candidate')
 def test_quota_not_parcel(self):
  c=zoning_identity('ผังเมืองรวมจังหวัดปทุมธานี พ.ศ. 2558','1.1')
  out=candidate(c,'detached',D)
  self.assertTrue(any(x['value']==15 and x['denominator']=='entire_zone' for x in out['percentages']))
 def test_pdf_demo_and_grounding(self):
  out=pdf_demo({'mode':'pdf_demo','case_id':'nongsuea-green','analysis_date':str(D)})
  r=out['results'][2];self.assertIsNone(r['parcel_legal_developable_pct'])
  self.assertTrue(any(x.get('hypothetical_area_m2')==800 for x in r['percentages']))
  all_ids={e['id'] for e in r['evidence']}
  self.assertTrue(all(p['citation_id'] in all_ids for p in r['percentages']))
  self.assertTrue(all(e['document_id'] not in ('PT_PROVINCE_2558','PT_LAMLUKKA_2555') for e in r['evidence']))
 def test_layout_scenario(self):
  from legal_rag.integration import layout_scenario
  r=layout_scenario(16000,4000,D)
  self.assertEqual(r['theoretical_saleable_pct'],71.43);self.assertEqual(r['status'],'illustrative_only')
  with self.assertRaises(ValueError):layout_scenario(16000,20000,D)
 def test_new_tkl_amendment(self):
  c=zoning_identity('ผังเมืองรวมเมืองท่าโขลง - คลองหลวง - รังสิต จังหวัดปทุมธานี พ.ศ. 2568','3.15','สีแดง')
  r=evaluate_pdf(c,'townhouse',D)
  self.assertEqual(r['screening_status'],'unknown');self.assertTrue(any(e['extraction']=='visually_checked_fragment' for e in r['evidence']))
 def test_pdf_served(self):
  c=app.test_client();r=c.get('/api/v1/legal/pdf/PT_NONGSUEA_2550')
  self.assertEqual(r.status_code,200);self.assertTrue(r.data.startswith(b'%PDF'));r.close()
  self.assertEqual(c.get('/api/v1/legal/pdf/invalid').status_code,404)
 def test_missing(self):
  c=zoning_identity('ผังเมืองรวมเมืองท่าโขลง - คลองหลวง - รังสิต จังหวัดปทุมธานี พ.ศ. 2552','1.9','สีเหลือง')
  r=evaluate_pdf(c,'detached',D)
  self.assertEqual(r['screening_status'],'unknown')
  self.assertTrue(any(e['document_id']=='PT_TKL_AMEND_2565' for e in r['evidence']))
 def test_no_future_law(self):
  c=zoning_identity('ผังเมืองรวมจังหวัดปทุมธานี พ.ศ. 2558','1.1','สีชมพู')
  r=evaluate_pdf(c,'detached',date(2000,1,1));self.assertEqual(r['screening_status'],'unknown');self.assertTrue(all(e['document_id']!='PT_PROVINCE_2558' for e in r['evidence']))
if __name__=='__main__':unittest.main()
