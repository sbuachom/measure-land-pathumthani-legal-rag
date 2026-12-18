import json,time,statistics
from pathlib import Path
from collections import Counter
from legal_rag import LegalEngine
root=Path(__file__).parent
cases=json.loads((root/'data/parcels.demo.json').read_text())
engine=LegalEngine()
correct=total=false_accept=evidence_count=decisive=0
times=[]; matrix=Counter(); statuses=Counter()
for c in cases:
    start=time.perf_counter(); out=engine.assess(c);times.append((time.perf_counter()-start)*1000)
    for r in out['results']:
        truth=c['expected'][r['use']]; pred=r['status']; total+=1;correct+=truth==pred
        false_accept+=pred=='eligible' and truth!='eligible'; matrix[f'{truth} -> {pred}']+=1;statuses[pred]+=1
        if pred!='needs_info':
            decisive+=1
            evidence_count+=all(z['evidence'] for z in r['zones'] if z['status']!='needs_info')
report={'synthetic':True,'model_mode':'retrieval_rule_demo (no LLM invoked)','cases':len(cases),'scenario_templates':10,'use_assessments':total,'agreement':correct/total,'false_acceptance_count':false_accept,'decisive_count':decisive,'decisive_evidence_coverage':evidence_count/decisive,'median_latency_ms':round(statistics.median(times),3),'p95_latency_ms':round(sorted(times)[int(.95*len(times))-1],3),'status_distribution':dict(statuses),'confusion_matrix':dict(matrix),'limitation':'Synthetic scenario regression only; repeated templates, no BAM ground truth; no LLM/GIS/network latency included.'}
(root/'docs/evaluation.demo.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False,indent=2))
