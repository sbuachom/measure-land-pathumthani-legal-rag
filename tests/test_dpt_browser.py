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
