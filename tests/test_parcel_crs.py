"""Regression check for the DOL-specified mapping coordinate operation."""
import unittest
from pyproj import Transformer, Geod
from pyproj.transformer import TransformerGroup
from tools.parcel_transform import transform_pipeline, TRANSFORM_ID
class ParcelCRSTest(unittest.TestCase):
    def test_pinned_epsg_1304(self):
        self.assertEqual(TRANSFORM_ID,'EPSG:1304')
        for code, xy in [(24047,(673480.6398910733,1546847.6426408638)),(24048,(340000.,1610000.))]:
            chosen=next(t for t in TransformerGroup(code,4326,always_xy=True).transformers if 'Indian 1975 to WGS 84 (2)' in t.description)
            expected=chosen.transform(*xy)
            actual=Transformer.from_pipeline(transform_pipeline(code)).transform(*xy)
            self.assertLess(Geod(ellps='WGS84').inv(*expected,*actual)[2],0.01)
    def test_sample_not_old_default(self):
        e,n=673480.6398910733,1546847.6426408638
        lon,lat=Transformer.from_pipeline(transform_pipeline(24047)).transform(e,n)
        self.assertAlmostEqual(lat,13.9895011647,places=8)
        self.assertAlmostEqual(lon,100.6030900266,places=8)
        self.assertGreater(Geod(ellps='WGS84').inv(100.601418,13.989961,lon,lat)[2],180)
if __name__=='__main__':unittest.main()
