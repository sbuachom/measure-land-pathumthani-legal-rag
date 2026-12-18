"""Regenerate unverified OCR sidecar. Review before enabling in manifest.
Requires tesseract CLI with tha and eng traineddata installed. Original PDFs unchanged.
"""
import argparse,fitz,tempfile,subprocess,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('pdf');p.add_argument('output');p.add_argument('--lang',default='tha+eng');a=p.parse_args()
with fitz.open(a.pdf) as doc,tempfile.TemporaryDirectory() as tmp:
    out={}
    for i,page in enumerate(doc):
        f=Path(tmp)/'p.png';page.get_pixmap(matrix=fitz.Matrix(2.5,2.5),alpha=False).save(f)
        r=subprocess.run(['tesseract',str(f),'stdout','-l',a.lang,'--psm','3'],check=True,capture_output=True,timeout=120)
        out[str(i+1)]=r.stdout.decode('utf8')
Path(a.output).write_text(json.dumps(out,indent=2,ensure_ascii=False),encoding='utf8')
print('OCR generated; manually inspect text and update manifest hash before use.')
