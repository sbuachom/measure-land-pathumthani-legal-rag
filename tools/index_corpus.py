"""Validate local source hashes and warm the page / clause retrieval index."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from legal_rag.pdf_rag import DOCS,pages,clauses,corpus_health,ROOT
import hashlib,json
for d in DOCS.values():
    if not d.get('file'):
        print('MISSING',d['id'],d['source_url']);continue
    f=ROOT/d['file']
    if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=d['sha256']:
        raise SystemExit('CORRUPT OR MISSING '+d['id'])
    print(d['id'],d['pages'],'PDF pages;',len(pages(d['id'])),'retrievable pages;',len(clauses(d['id'])),'indexed clauses;',d['index_status'])
print(json.dumps(corpus_health(),ensure_ascii=False,indent=2))
