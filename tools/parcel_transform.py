"""Pinned coordinate operation for cadastral data. No heuristic image shifts."""
# DOL GIS training manual (p. 141,159) specifies Indian 1975 to WGS 84 (2)
# EPSG:1304 for Google Satellite / KML interoperability, not auto-selected 1812.
TRANSFORM_ID='EPSG:1304'
SOURCE_GUIDANCE='https://www.dol.go.th/media/813280638332440576/migration/2025/10/WXsLGo0gaKMTYmwhu6ib8A7q.pdf'
def transform_pipeline(epsg):
 zone={24047:47,24048:48}[epsg]
 return f'+proj=pipeline +step +inv +proj=utm +zone={zone} +ellps=evrst30 +step +proj=push +v_3 +step +proj=cart +ellps=evrst30 +step +proj=helmert +x=210 +y=814 +z=289 +step +inv +proj=cart +ellps=WGS84 +step +proj=pop +v_3 +step +proj=unitconvert +xy_in=rad +xy_out=deg'
