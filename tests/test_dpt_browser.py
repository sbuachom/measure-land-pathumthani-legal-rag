import os
import unittest
from unittest.mock import MagicMock, patch
import selenium_dpt_server as dpt

class DptBrowserTests(unittest.TestCase):
    @patch.dict(os.environ,{"DPT_BROWSER":"firefox","DPT_HEADLESS":"1"},clear=False)
    @patch("selenium_dpt_server.webdriver.Chrome")
    @patch("selenium_dpt_server.webdriver.Firefox")
    def test_firefox_keeps_security_and_does_not_need_cdp(self, fire, chrome):
        driver=dpt.create_dpt_browser()
        self.assertIs(driver,fire.return_value)
        chrome.assert_not_called()
        self.assertFalse(driver._landuse_cdp_enabled)
        self.assertNotIn("--no-sandbox",fire.call_args.kwargs["options"].arguments)
        self.assertFalse(fire.call_args.kwargs["options"].accept_insecure_certs)

    @patch("selenium_dpt_server.threading.Thread")
    def test_polygon_lookup_uses_interior_point_for_concave_polygon(self, thread):
        ring=[[100.60,13.98],[100.61,13.98],[100.61,13.981],[100.601,13.981],[100.601,13.99],[100.60,13.99],[100.60,13.98]]
        geom={"type":"Polygon","coordinates":[ring]}
        with dpt.app.test_client() as c:
            r=c.post("/open-dpt",json={"lat":13.984,"lng":100.605,"geometry":geom})
            self.assertEqual(r.status_code,200)
            self.assertTrue(dpt.point_in_polygon(r.json["lookup_point"],geom))
            args=thread.call_args.kwargs["args"]
            self.assertEqual((args[1],args[2]),(r.json["lookup_point"]["lat"],r.json["lookup_point"]["lng"]))

    @patch("selenium_dpt_server.run_case_3_bma")
    @patch("selenium_dpt_server.update_job")
    @patch("selenium_dpt_server.run_case_1_dpt")
    @patch("selenium_dpt_server.create_dpt_browser")
    def test_pathum_timeout_never_routes_to_bangkok(self, browser, run, update, bma):
        run.side_effect=dpt.TimeoutException("search menu timeout")
        dpt.process_landuse_check("test-pathum",13.972946,100.616011)
        bma.assert_not_called()
        result=update.call_args.kwargs["result"]
        self.assertEqual(result["case"],"CASE_1_DPT_TIMEOUT")
        self.assertIsNone(result["dpt"]["zone_color"])
        self.assertIsNone(result["dpt"]["zone_code"])

    @patch("selenium_dpt_server.run_case_3_bma")
    def test_missing_dpt_not_bangkok(self,bma):
        result=dpt.run_case_2_fallback(MagicMock(),MagicMock(),13.972946,100.616011,"test")
        bma.assert_not_called()
        self.assertFalse(result["found"])
        self.assertEqual(result["provider"],"dpt")

    @patch("selenium_dpt_server.run_case_3_bma")
    @patch("selenium_dpt_server.update_job")
    @patch("selenium_dpt_server.run_case_1_dpt")
    @patch("selenium_dpt_server.create_dpt_browser")
    def test_webgl_failure_reports_unavailable_identity(self,browser,run,update,bma):
        run.side_effect=dpt.DptRenderingUnavailable("WebGL2 unavailable")
        dpt.process_landuse_check("webgl-failed",13.972946,100.616011)
        bma.assert_not_called()
        result=update.call_args.kwargs["result"]
        self.assertEqual(result["case"],"CASE_1_DPT_WEBGL2_UNAVAILABLE")
        self.assertFalse(result["found"])
        self.assertIsNone(result["dpt"]["zone_color"])
        self.assertIsNone(result["dpt"]["zone_code"])
