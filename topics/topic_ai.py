"""Optional planning-only AI and embedding adapters; no scripture input."""
import json,os,sys,re
from pathlib import Path
from topic_engine import Hold,cosine,validate_ai_choice
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import phase3_cloudflare as cf
EMBEDDING_MODEL="@cf/baai/bge-m3"
WRITER="@cf/openai/gpt-oss-20b"
def quota_gate():
    if os.environ.get("FREE_PLAN_CONFIRMED","").strip().lower()!="true":
        raise Hold("Confirm Workers Free and quota before AI calls")
def embeddings(labels,*,budget=None):
    quota_gate()
    if not isinstance(labels,list) or not 1<=len(labels)<=8 or any(not isinstance(v,str) or not v.isascii() or not v or len(v)>250 for v in labels):
        raise Hold("Only bounded original planning labels accepted")
    payload={"text":labels}
    r=budget("embedding",EMBEDDING_MODEL,payload) if budget is not None else cf.api("/ai/run/"+EMBEDDING_MODEL,cf.secret("CLOUDFLARE_API_TOKEN"),"POST",payload)
    data=r.get("data") if isinstance(r,dict) else None
    if not isinstance(data,list) or len(data)!=len(labels):raise Hold("Unexpected embedding response schema")
    dims=len(data[0]) if isinstance(data[0],list) else 0
    if not dims:raise Hold("Empty embedding")
    for v in data:cosine(v,data[0])
    return data
def parse_proposal(result,selection):
    # Some endpoints supply JSON as a structured response or a single fenced JSON
    # object. Do not extract JSON from surrounding prose/reasoning.
    raw=cf.text_response(result)
    if raw is None and isinstance(result,dict) and isinstance(result.get("response"),dict):
        raw=json.dumps(result["response"])
    if not isinstance(raw,str):raise Hold("Missing model final answer")
    raw=raw.strip()
    fence=re.fullmatch(r"```(?:json)?\s*(\{[\s\S]*\})\s*```",raw,re.I)
    if fence:raw=fence.group(1)
    return validate_ai_choice(raw,selection)
def propose(selection,library,*,budget=None):
    quota_gate()
    if selection.get("status")!="SELECTED":raise Hold("No eligible pool")
    eligible={p["topic_id"] for p in selection["candidate_pool"]}
    labels=[{"topic_id":t["topic_id"],"title":t["title"],"category":t["category"]} for t in library if t["topic_id"] in eligible]
    prompt=(ROOT/"topics/topic_agent_prompt.md").read_text()
    payload={"messages":[{"role":"system","content":prompt},{"role":"user","content":json.dumps(labels)}],"max_tokens":1024,"stream":False,"reasoning_effort":"low"}
    r=budget("writer",WRITER,payload) if budget is not None else cf.api("/ai/run/"+WRITER,cf.secret("CLOUDFLARE_API_TOKEN"),"POST",payload)
    return parse_proposal(r,selection)
def smoke():
    from topic_engine import select_daily,load_library
    labels=["Kindness to neighbors","Helping nearby families","Time management"]
    vec=embeddings(labels)
    print("Phase 6 embedding endpoint PASS: response dimensions "+str(len(vec[0]))+"; no calibration claimed")
    lib=load_library()
    selected=select_daily("2026-12-04",lib,[],"synthetic-smoke",history_complete=True)
    result=propose(selected,lib)
    assert result["publishable"] is False
    print("Phase 6 GPT planning proposal PASS: eligible ID and JSON shape; no production approval")
if __name__=="__main__":
    try:smoke()
    except (Hold,cf.SmokeError) as e:
        print("BLOCKED: "+str(e),file=sys.stderr);sys.exit(1)
