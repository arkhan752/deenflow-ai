"""Production admission only for explicit full-verse quotations in authentic source records.
No inferred theology, source prose to AI, or claim of qualified human review.
"""
import datetime as dt,json,re,sys,unicodedata
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("scripts","research","topics","editorial"):
    sys.path.insert(0,str(ROOT/folder))
from phase9_daily import canonical,sha,SmokeError
from phase27_approved import verified_candidate,make_seed,digest,SOURCE
from phase27_database import queue
from phase27_verification import rights_ok,verify,canonical_candidates
from phase27_scholar_batch import page_confirm
from phase14_generation import quran,hadith
from hadith_source import fetch_pair,sahih_gate
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote

STAGE="PHASE29_DIRECT_APPROVAL"
CHECK="PHASE29_DIRECT_CHECK"
VERSION="EXPLICIT_FULL_VERSE_QUOTE_V1"
TOPICS=frozenset(("ibadat-03","ibadat-05","ibadat-06","akhlaq-01","akhlaq-04","akhlaq-09","akhlaq-10"))
BRIEF="Asal ayat aur hadees ko saath parhein; deeni taleem ko samajhne mein ehtiyat aur tawajjoh rakhein."
GUARDRAILS=["Use only the neutral educational brief; do not infer a topic claim from lexical matches.","Do not claim a cause of revelation, new ruling, interpretation, guaranteed outcome or scholarly approval.","Invite readers to read the verbatim evidence; do not paraphrase or explain its meaning beyond the brief."]
PREPARED="PHASE29_DIRECT_PREPARED"
def need(ok,reason):
    if not ok:raise SmokeError(reason)
def normalize(text):
    # Comparison only. Never render or save normalized scripture.
    t=unicodedata.normalize("NFKC",text).translate(str.maketrans("ٱ","ا"))
    t="".join(c for c in t if unicodedata.category(c)!="Mn" and c!="ـ")
    return " ".join(t.split())
def explicit_quote(verse,arabic):
    v=normalize(verse)
    if len(v.split())<5 or len(v)<25:return False
    # Require an explicit attribution immediately followed by one delimited full quote.
    # No partial verse, bare occurrence, or unmatched/multiple quotation accepted.
    text=normalize(arabic)
    markers=r"(?:قال الله تعالى|قال الله عز وجل|قال الله سبحانه وتعالى|قال الله تبارك وتعالى)\s*[:：]?\s*"
    matches=[]
    for op,cl in (("﴿","﴾"),("{","}"),("«","»"),("“","”")):
        matches+=re.findall(markers+re.escape(op)+r"\s*([^"+re.escape(cl)+r"]+?)\s*"+re.escape(cl),text)
    return len(matches)==1 and matches[0].strip()==v
def eligible(c):
    from phase29_source_approval import exclusions
    from phase29_recitation import BASIS,TOPIC
    if (c["ayah_id"],c["hadith_provider_id"]) in exclusions():return False
    if c.get("discovery_method")==BASIS:return c["topic_id"]==TOPIC
    return c["topic_id"] in TOPICS

def basis(c):
    from phase29_recitation import BASIS
    return BASIS if c.get("discovery_method")==BASIS else VERSION
def review_record(c,ev,key,when):
    links=["https://quran.com/"+c["ayah_id"].replace(":","/"),"https://hadeethenc.com/ar/browse/hadith/"+c["hadith_provider_id"]]
    if ev["canonical_evidence_status"]=="EXTERNAL_COLLECTION_REVIEW_REQUIRED":links.append(ev["collection_url"])
    return {"candidate_run_id":key,"verification_sha256":digest(ev),"decision":"APPROVED","reviewer_id":"automated-direct-evidence-v1","reviewed_at":when,"canonical_id":ev["canonical_id"],"relationship_kind":"DIRECT","reviewed_brief":BRIEF,"evidence_links":links}
def prove(query,key,*,qfetch=quran,hfetch=hadith,pair_fetch=fetch_pair,page_fn=page_confirm):
    c,ev=verified_candidate(query,key)
    need(eligible(c) and not ev.get("report_record_sha256"),"HOLD_SCOPE")
    need(not query("SELECT ayah_id FROM used_ayahs WHERE ayah_id=?",[c["ayah_id"]]) and not query("SELECT canonical_id FROM used_hadiths WHERE canonical_id=? OR source_record_id=?",[ev["canonical_id"],c["hadith_provider_id"]]),"REFERENCE_USED")
    q=qfetch(*map(int,c["ayah_id"].split(":")));h=hfetch(c["hadith_provider_id"])
    need(verify(c,query,qfetch=lambda *_:q,hfetch=lambda *_:h)==ev.get("source_evidence",ev),"SOURCE_CHANGED")
    raw=pair_fetch(c["hadith_provider_id"]);sahih_gate(raw)
    need(raw["id"]==h["id"] and raw["grade"]==h["grade"] and raw["urdu"]==h["urdu"] and raw["attribution"]==h["attribution"] and raw["reference"]==h["reference"],"ARABIC_RECORD_BINDING")
    refs=canonical_candidates(raw["reference"])|canonical_candidates(raw["attribution"])
    need(refs in (set(),{ev["canonical_id"]}),"CANONICAL_CONFLICT")
    if ev["canonical_evidence_status"]=="EXTERNAL_COLLECTION_REVIEW_REQUIRED":page_fn(c["hadith_provider_id"],ev["canonical_id"])
    from phase29_source_approval import settings,signals
    if basis(c)==VERSION:
        local=signals(q,h,settings()["topics"][c["topic_id"]])
        need(all(local.values()),"HOLD_TOPIC_SIGNAL")
        need(explicit_quote(q["arabic"],raw["arabic"]),"HOLD_NO_EXPLICIT_FULL_QUOTE")
    else:
        from phase29_recitation import verify_recitation
        local=verify_recitation(c,raw)
    return c,ev,{"method":basis(c),"verification_sha256":digest(ev),"quran_arabic_sha256":sha(q["arabic"].encode()),"hadith_arabic_sha256":sha(raw["arabic"].encode()),"hadith_urdu_sha256":sha(raw["urdu"].encode()),"local_signals":local,"full_explicit_quote":True,"qualified_religious_review":False}
def direct_seed(c,ev,review,key):
    seed=make_seed(c,ev,review,key)
    return {**seed,"automated_evidence_guardrails":GUARDRAILS,"approval_basis":basis(c)}
def bound_seed(c,ev,key,data):
    need(set(data)=={"proof","review","seed_sha256","qualified_religious_review","approval_basis"} and data["qualified_religious_review"] is False and data["approval_basis"]==basis(c) and eligible(c) and not ev.get("report_record_sha256"),"DIRECT_SCOPE")
    p=data["proof"];r=data["review"];m=ev["source_metadata"]
    expected_signals={"quran_topic_signal":True,"hadith_topic_signal":True} if basis(c)==VERSION else {"explicit_recitation":True,"printed_reference_matches":True}
    need(set(p)=={"method","verification_sha256","quran_arabic_sha256","hadith_arabic_sha256","hadith_urdu_sha256","local_signals","full_explicit_quote","qualified_religious_review"} and p["method"]==basis(c) and p["verification_sha256"]==digest(ev) and p["quran_arabic_sha256"]==m["quran_arabic_sha256"] and p["hadith_urdu_sha256"]==m["hadith_urdu_sha256"] and re.fullmatch("[a-f0-9]{64}",p["hadith_arabic_sha256"]) is not None and p["local_signals"]==expected_signals and p["full_explicit_quote"] is True and p["qualified_religious_review"] is False,"DIRECT_PROOF_BINDING")
    need(r==review_record(c,ev,key,r["reviewed_at"]),"DIRECT_REVIEW_BINDING")
    seed=direct_seed(c,ev,r,key)
    need(digest(seed)==data["seed_sha256"],"DIRECT_SEED_BINDING")
    return seed
def admit(query,key,*,prove_fn=prove):
    need(rights_ok(query),"SOURCE_RIGHTS_HOLD")
    need(not query("SELECT run_id FROM execution_logs WHERE run_id=? AND stage IN ('PHASE27_PAIR_APPROVAL',?) AND outcome IN ('APPROVED','REVOKED')",[key,STAGE]),"ALREADY_RESOLVED")
    c,ev,proof=prove_fn(query,key)
    prepared=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=?",[key,PREPARED])
    if not prepared:
        now=dt.datetime.now(dt.timezone.utc).isoformat()
        r=review_record(c,ev,key,now);seed=direct_seed(c,ev,r,key)
        data={"proof":proof,"review":r,"seed_sha256":digest(seed),"qualified_religious_review":False,"approval_basis":basis(c)}
        query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'PREPARED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[key,PREPARED,canonical(data),key,PREPARED])
        prepared=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=?",[key,PREPARED])
    need(len(prepared)==1 and prepared[0]["outcome"]=="PREPARED","PREPARED_RECEIPT")
    data=json.loads(prepared[0]["detail"]);need(data["proof"]==proof,"PREPARED_SOURCE_CHANGED")
    seed=bound_seed(c,ev,key,data);now=data["review"]["reviewed_at"]
    eid="PHASE29-"+digest(data)
    query("INSERT INTO hadith_alias_registry(source_id,source_record_id,canonical_id,collection_reference,evidence_id,reviewed_at,status) SELECT ?,?,?,?,?,?,'VERIFIED' WHERE NOT EXISTS(SELECT 1 FROM hadith_alias_registry WHERE canonical_id=?) ON CONFLICT(source_id,source_record_id) DO NOTHING",[SOURCE,seed["hadith_provider_id"],seed["canonical_id"],seed["collection_reference"],eid,now,seed["canonical_id"]])
    expected={"canonical_id":seed["canonical_id"],"collection_reference":seed["collection_reference"],"status":"VERIFIED","evidence_id":eid}
    need(query("SELECT canonical_id,collection_reference,status,evidence_id FROM hadith_alias_registry WHERE source_id=? AND source_record_id=?",[SOURCE,seed["hadith_provider_id"]])==[expected],"ALIAS_CONFLICT")
    encoded=canonical(data)
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'APPROVED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage IN ('PHASE27_PAIR_APPROVAL',?))",[key,STAGE,encoded,key,STAGE])
    need(query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=?",[key,STAGE])==[{"outcome":"APPROVED","detail":encoded}],"DIRECT_APPROVAL_READBACK")
    return seed
def admitted_pairs(query):
    rows=query("SELECT run_id,detail FROM execution_logs WHERE stage=? AND outcome='APPROVED' ORDER BY log_id LIMIT 1000",[STAGE])
    need(len(rows)<1000,"DIRECT_POOL_LIMIT")
    if rows:need(rights_ok(query),"SOURCE_RIGHTS_HOLD")
    out=[];seen=set()
    for row in rows:
        key=row["run_id"];need(key not in seen,"DIRECT_DUPLICATE");seen.add(key)
        if query("SELECT run_id FROM execution_logs WHERE run_id=? AND stage IN ('PHASE27_PAIR_APPROVAL',?) AND outcome='REVOKED'",[key,STAGE]):continue
        c,ev=verified_candidate(query,key);data=json.loads(row["detail"]);seed=bound_seed(c,ev,key,data)
        expected={"canonical_id":seed["canonical_id"],"collection_reference":seed["collection_reference"],"status":"VERIFIED","evidence_id":"PHASE29-"+digest(data)}
        need(query("SELECT canonical_id,collection_reference,status,evidence_id FROM hadith_alias_registry WHERE source_id=? AND source_record_id=?",[SOURCE,seed["hadith_provider_id"]])==[expected],"DIRECT_ALIAS_BINDING")
        out.append((c["topic_id"],seed))
    return out
def run(query,day):
    need(rights_ok(query),"SOURCE_RIGHTS_HOLD")
    done={r["run_id"] for r in query("SELECT DISTINCT run_id FROM execution_logs WHERE stage IN ('PHASE27_PAIR_APPROVAL',?) AND outcome IN ('APPROVED','REVOKED')",[STAGE])}
    prior={r["candidate"]:r["last_day"] for r in query("SELECT json_extract(detail,'$.candidate_run_id') AS candidate,MAX(json_extract(detail,'$.day')) AS last_day FROM execution_logs WHERE stage=? GROUP BY candidate",[CHECK])}
    result={"checked":0,"admitted":0,"held":0,"out_of_scope":0}
    for row in sorted(queue(query),key=lambda x:(prior.get(x["run_id"],""),x["run_id"])):
        key=row["run_id"];c=row["detail"]["candidate"]
        if key in done or prior.get(key)==day:continue
        if not eligible(c):result["out_of_scope"]+=1;continue
        if result["checked"]>=5:break
        result["checked"]+=1;attempt="P29D-"+sha(canonical([key,day]).encode())[:40]
        try:
            admit(query,key);outcome="ADMITTED";reason="EXPLICIT_SOURCE_EVIDENCE";result["admitted"]+=1
        except Exception as err:
            outcome="HOLD";reason=str(err) if isinstance(err,SmokeError) and str(err) in {"HOLD_SCOPE","REFERENCE_USED","SOURCE_CHANGED","ARABIC_RECORD_BINDING","CANONICAL_CONFLICT","HOLD_TOPIC_SIGNAL","HOLD_NO_EXPLICIT_FULL_QUOTE","ALIAS_CONFLICT","ALREADY_RESOLVED"} else type(err).__name__;result["held"]+=1
        query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,?,? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[attempt,CHECK,outcome,canonical({"candidate_run_id":key,"day":day,"reason":reason}),attempt,CHECK])
    print("PHASE29 DIRECT "+canonical(result),flush=True);return result
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    run(lambda sql,params=None:remote(db,token,sql,params),dt.datetime.now(dt.timezone.utc).date().isoformat())
if __name__=="__main__":main()
