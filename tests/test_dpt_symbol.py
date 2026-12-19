import base64
import unittest
import fitz
import numpy as np
from legal_rag.dpt_symbol import decode_dpt_symbol,is_dpt_usecode_url
from legal_rag.dpt_identity import merge_identity,complete
URL="https://landuseplan.dpt.go.th/files/images/usecode/synthetic.png"
PLAN="ผังเมืองรวมจังหวัดขอนแก่น"

def icon(rgb,pattern=False):
    data=np.zeros((64,64,3),dtype=np.uint8)
    data[:]=rgb
    if pattern:data[:,32:]=[255,255,255]
    p=fitz.Pixmap(fitz.csRGB,64,64,data.tobytes(),False)
    return "data:image/png;base64,"+base64.b64encode(p.tobytes("png")).decode("ascii")

class OriginalSymbolTests(unittest.TestCase):
    def test_solid_from_original_example_color_family(self):
        # Synthetic PNG using the color family of the original archived report.
        # This is not a live coordinate/result.
        result=decode_dpt_symbol(icon([244,124,149]),URL)
        self.assertEqual(result["color"],"สีชมพู")
        zone=merge_identity({},{"plan_name":PLAN,"area_text":"บริเวณ : 1.17","symbol":result},allow_legend_candidate=False)
        self.assertEqual(zone["zone_code"],"1.17")
        self.assertEqual(zone["zone_color"],"สีชมพู")
        self.assertTrue(complete(zone))
        self.assertEqual(zone["landuse_image_data_url"],result["data_url"])
        self.assertIn("symbol",zone["routing"]["color_source"])

    def test_solid_primary_colors(self):
        for rgb,color in [([255,0,0],"สีแดง"),([255,255,0],"สีเหลือง"),([250,145,10],"สีส้ม"),([30,155,45],"สีเขียว")]:
            self.assertEqual(decode_dpt_symbol(icon(rgb),URL)["color"],color)
    def test_patterns_not_guessed(self):
        r=decode_dpt_symbol(icon([45,145,40],pattern=True),URL)
        self.assertIsNone(r["color"])
        self.assertIn("data_url",r)
    def test_only_dpt_symbol_host_and_png(self):
        self.assertFalse(is_dpt_usecode_url("https://landuseplan.dpt.go.th.evil.test/files/images/usecode/p.png"))
        self.assertFalse(is_dpt_usecode_url("http://landuseplan.dpt.go.th/files/images/usecode/p.png"))
        self.assertEqual(decode_dpt_symbol("data:image/png;base64,not-base64",URL),{})
    def test_actual_never_substitutes_pdf_legend(self):
        tkl="ผังเมืองรวมเมืองท่าโขลง - คลองหลวง - รังสิต จังหวัดปทุมธานี"
        result=merge_identity({"code":"3.9","plan_name":tkl},{},allow_legend_candidate=False)
        self.assertIsNone(result["zone_color"])
        self.assertFalse(complete(result))
    def test_conflict_between_symbol_and_api(self):
        r=decode_dpt_symbol(icon([255,255,0]),URL)
        z=merge_identity({"code":"1.17","color":"สีแดง","plan_name":PLAN},{"area_text":"1.17","symbol":r},allow_legend_candidate=False)
        self.assertFalse(complete(z))
        self.assertTrue(z["routing"]["legend_conflict"])
    def test_unassociated_icon_is_not_combined_with_api(self):
        z=merge_identity({"code":"1.17","plan_name":PLAN},{"symbol":decode_dpt_symbol(icon([255,255,0]),URL)},allow_legend_candidate=False)
        self.assertFalse(complete(z))
