"""Pure allow-listed DPT identity decoder (never passes legal text)."""
import json,re
from .zoning import normalize_code,explicit_color,plan_id,zoning_identity

WRAPPERS={"data","result","results","items","rows","value","payload","response","attributes","properties","features","d"}
PLAN=("planname","planfullname","plan_title","plan","plandesc")
CODE=("zonecode","areacode","zoneno","area_no","zone_no","name")
COLOR=("colorname","colourname","zonecolor","landusecolor","color","colour","colorlabel","colorth")
TYPE=("landusename","landusetype","landusedesc")
def key(s):return re.sub(r"[^a-z0-9]","",str(s).lower())
def first(row,names):
 for n in names:
  v=row.get(key(n))
  if isinstance(v,(str,int,float)) and str(v).strip():return str(v).strip()
 return ""
def rows(value,depth=0):
 if depth>12:return
 if isinstance(value,str):
  if value.lstrip().startswith(("{","[")):
   try:yield from rows(json.loads(value),depth+1)
   except (ValueError,TypeError):pass
 elif isinstance(value,list):
  for child in value:yield from rows(child,depth+1)
 elif isinstance(value,dict):
  row={key(k):v for k,v in value.items()}
  code=first(row,CODE); plan=first(row,PLAN); color=first(row,COLOR); land=first(row,TYPE)
  if normalize_code(code) and (plan or color or land):
   yield {"plan_name":plan,"code":code,"color":color,"landuse_name":land}
  # Never traverse data2, commands, prohibitions or other legal summaries.
  for k,v in row.items():
   if k in {key(x) for x in WRAPPERS}:yield from rows(v,depth+1)
def parse_dpt_appdata(raw):
 candidates=list(rows(raw))
 if not candidates:return {}
 # All nonempty values must agree on plan/area; avoid mixing polygons.
 codes={normalize_code(r["code"]) for r in candidates}
 plans={plan_id(r["plan_name"]) or r["plan_name"] for r in candidates if r["plan_name"]}
 colors={c for r in candidates for v in (r["color"],r["landuse_name"]) if (c:=explicit_color(v))}
 if len(codes)>1 or len(plans)>1 or len(colors)>1:return {"ambiguous":True}
 chosen=max(candidates,key=lambda r:sum(bool(v) for v in r.values())).copy()
 for k in chosen:
  if not chosen[k]:chosen[k]=next((r[k] for r in candidates if r[k]),"")
 if colors:chosen["color"]=next(iter(colors))
 return chosen

def merge_identity(parsed,page,*,allow_legend_candidate=True):
 """Join only compatible API and visible point result. Never infer from code alone."""
 api_code=normalize_code(parsed.get("code"))
 dom_code=normalize_code(page.get("area_text"))
 api_plan=parsed.get("plan_name")
 dom_plan=page.get("plan_name")
 conflict=bool(parsed.get("ambiguous") or (api_code and dom_code and api_code!=dom_code) or
  (plan_id(api_plan) and plan_id(dom_plan) and plan_id(api_plan)!=plan_id(dom_plan)))
 # Prefer title with recognizable plan when fallback text has no exact name.
 plan=next((v for v in (api_plan,dom_plan) if plan_id(v)),api_plan or dom_plan)
 # Keep reported edition where the equivalent plan title has one.
 if api_plan and dom_plan and plan_id(api_plan)==plan_id(dom_plan) and plan_id(api_plan):
  plan=max((api_plan,dom_plan),key=len)
 symbol=page.get("symbol") or {}
 # The swatch belongs to the visible card only if its area code was read too.
 symbol_color=symbol.get("color") if dom_code else None
 result=zoning_identity(plan,dom_code or api_code,parsed.get("color"),parsed.get("landuse_name"),page.get("color"),page.get("landuse_name"),symbol_color)
 if symbol.get("data_url") and dom_code:
  result["landuse_image_data_url"]=symbol["data_url"]
  result["routing"]["symbol_source_url"]=symbol.get("source_url")
  if symbol_color and result["zone_color"]==symbol_color:
   result["routing"]["color_source"]="DPT usecode symbol (solid color)"
 # Live point mode never substitutes a historical PDF color for a missing DPT color.
 if not allow_legend_candidate and str(result["routing"].get("color_source") or "").startswith("PDF"):
  result["zone_color"]=None
  result["routing"]["color_source"]=None
  result["routing"].pop("color_evidence_pdf",None)
 if conflict:result["routing"]["legend_conflict"]=True
 result["routing"]["effective_date_reported"]=page.get("effective_date") or None
 return result

def complete(identity):
 return bool(identity.get("zone_code") and identity.get("zone_color") and not identity.get("routing",{}).get("legend_conflict"))
