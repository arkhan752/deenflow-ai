"""First-release original-prose critic and embedding baseline.
No source quotations are transmitted to an AI service. Separate composite
review audit; never claims a full-source critic PASS or a calibrated threshold.
"""
import datetime as dt,json,math,os,sys
from zoneinfo import ZoneInfo
from phase9_daily import ROOT,canonical,sha,SmokeError
from phase9_live_budget import build
from phase9_inference import MODELS
from phase3_cloudflare import secret,text_response
from phase6_seed_d1 import find_db,remote
from phase10_register_first_release import STAGE
import content_engine as ce
CHECKS=("clear_roman_urdu","consistent_with_reviewed_brief","practical_actions_supported","no_unsupported_ruling","no_unsupported_tafsir","summary_not_presented_as_quote")
BRIEF="Quran 2:153 encourages patience and prayer when seeking help. Sahih Muslim 2999 describes the believer responding to good circumstances with gratitude and hardship with patience. Thematic connection only; no claim about occasion of revelation, specific guaranteed outcome, or new religious ruling."
def parse_critic(result):
    raw=text_response(result)
    if raw is None and isinstance(result,dict) and isinstance(result.get("response"),dict):raw=result["response"]
    x=ce.strict_json(raw)
    if set(x)!={"decision","checks","issues"} or x["decision"] not in ("PASS","REJECT") or not isinstance(x["checks"],dict) or set(x["checks"])!=set(CHECKS) or any(type(v) is not bool for v in x["checks"].values()) or not isinstance(x["issues"],list) or len(x["issues"])>10 or any(not isinstance(v,str) or len(v)>300 for v in x["issues"]):raise SmokeError("EDITORIAL_RESPONSE_SCHEMA")
    return x
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token);query=lambda sql,params=None:remote(db,token,sql,params)
    r=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage='FIRST_RELEASE_STAGE'",["FIRST-RELEASE-STAGED-"+STAGE])
    if len(r)!=1 or r[0]["outcome"]!="STAGED_PRIVATE" or sha(r[0]["detail"].encode())!=STAGE:raise SmokeError("STAGE_MISSING")
    stage=json.loads(r[0]["detail"])
    reg=query("SELECT outcome FROM execution_logs WHERE run_id=? AND stage='FIRST_RELEASE_REGISTRY'",["FIRST-RELEASE-REGISTRY-"+STAGE])
    if reg!=[{"outcome":"SCOPED_REGISTERED"}]:raise SmokeError("SCOPED_REGISTRY_MISSING")
    draft=json.loads((ROOT/"config/phase12_first_review_draft.json").read_text())
    if ce.digest(draft)!=stage["draft_sha256"]:raise SmokeError("DRAFT_MISMATCH")
    writer=ce.validate_writer(draft["writer"])
    summaries={k:ce.roman(v,110,k) for k,v in draft["visual_summaries"].items()}
    # Only independently authored prose and original thematic brief; no protected text.
    prose={"writer":writer,"visual_summaries":summaries}
    if not canonical(prose).isascii():raise SmokeError("PROSE_SCOPE")
    date=(dt.datetime.now(ZoneInfo("Asia/Kolkata")).date()+dt.timedelta(days=1)).isoformat()
    key="FIRST-RELEASE-EDITORIAL-"+STAGE
    if query("SELECT COUNT(*) AS n FROM execution_logs WHERE run_id=? AND stage='FIRST_RELEASE_EDITORIAL'",[key])[0]["n"]:raise SmokeError("EDITORIAL_ALREADY_ATTEMPTED")
    ticket=query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?, 'FIRST_RELEASE_EDITORIAL','STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='FIRST_RELEASE_EDITORIAL') RETURNING run_id",[key,date,key])
    if ticket!=[{"run_id":key}]:raise SmokeError("EDITORIAL_LOCK")
    invoke=build(query,date)
    instruction="Review original Roman Urdu educational prose only against the supplied independently reviewed thematic brief. Do not assess or regenerate source Arabic or Urdu, claim scholarly authority, invent new references, or add religious rulings. Return exactly one JSON object with decision PASS or REJECT, checks object with the six exact keys each boolean, and issues array of short strings. Reject any unsupported claim or issue. Check keys: "+",".join(CHECKS)
    payload={"messages":[{"role":"system","content":instruction},{"role":"user","content":canonical({"brief":BRIEF,"prose":prose})}],"max_tokens":500,"stream":False}
    critic=parse_critic(invoke("critic",MODELS["critic"],payload))
    passed=critic["decision"]=="PASS" and all(critic["checks"].values()) and not critic["issues"]
    report={"scope":"ORIGINAL_PROSE_ONLY","stage_sha256":STAGE,"critic_model":MODELS["critic"],"critic_prompt_sha256":sha(canonical(payload).encode()),"critic_result":critic,"source_integrity":"DETERMINISTIC_VERIFIED","religious_review":"OWNER_ATTESTED","full_source_ai_review":False,"full_post_semantic_calibrated":False,"publishable":False}
    if passed:
        # First post has no prior production history; do not assert calibrated similarity.
        count=query("SELECT COUNT(*) AS n FROM posts WHERE state IN ('PUBLISHED','PUBLISHING','PUBLISH_UNCERTAIN') OR EXISTS(SELECT 1 FROM reservations r WHERE r.post_id=posts.post_id)")[0]["n"]
        text=" ".join([writer["title"],writer["introduction"],writer["understanding"],*writer["actions"],writer["caption"],writer["cta"],*summaries.values()])
        if len(text.encode())>1024:raise SmokeError("EMBEDDING_LENGTH")
        result=invoke("embedding",MODELS["embedding"],{"text":[text]})
        data=result.get("data")
        if not isinstance(data,list) or len(data)!=1 or not isinstance(data[0],list) or len(data[0])!=1024 or any(type(v) not in (int,float) or not math.isfinite(v) for v in data[0]) or not any(data[0]):raise SmokeError("EMBEDDING_RESPONSE")
        report.update({"embedding_model":MODELS["embedding"],"semantic_text_sha256":sha(text.encode()),"embedding":data[0],"history_count":count,"semantic_status":"EMPTY_HISTORY_BASELINE" if count==0 else "HOLD_HISTORY_REVIEW"})
    outcome="PROSE_PASS" if passed else "REJECT"
    encoded=canonical(report)
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'FIRST_RELEASE_EDITORIAL_RESULT',?,?)",[key,outcome,encoded])
    if query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage='FIRST_RELEASE_EDITORIAL_RESULT'",[key])!=[{"outcome":outcome,"detail":encoded}]:raise SmokeError("EDITORIAL_READBACK")
    print("FIRST_RELEASE_EDITORIAL_RESULT "+canonical({"status":outcome,"scope":report["scope"],"semantic_status":report.get("semantic_status","HOLD"),"embedding_dimensions":len(report.get("embedding",[])),"report_sha256":sha(encoded.encode()),"full_source_ai_review":False,"publishable":False}))
if __name__=="__main__":
    try:main()
    except SmokeError as e:sys.exit("FIRST_RELEASE_EDITORIAL_HOLD "+(str(e) if str(e).isupper() and len(str(e))<64 else "SANITIZED"))
    except Exception:sys.exit("FIRST_RELEASE_EDITORIAL_HOLD SANITIZED")
