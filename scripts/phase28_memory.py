"""Bind future semantic screens to original editorial notes and classifier code.
Existing reservations retain their prior verified contract. Never relax a live gate.
"""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial"):sys.path.insert(0,str(ROOT/f))
from phase9_daily import canonical,sha,SmokeError
from phase16_semantic import full_prose,validate_vectors
from phase9_inference import MODELS
from topic_engine import cosine
from hybrid_semantic import decide
def need(ok,reason):
    if not ok:raise SmokeError(reason)
def daily_thresholds(cfg=None):
    if cfg is None:
        cfg=json.loads((ROOT/"config/topic_engine_config.json").read_text(encoding="utf-8"))["similarity"]["supervised_policy"]
    return cfg.get("autonomous_review_threshold",cfg["review_threshold"]),cfg["hard_reject"]
def fingerprint():
    names=("topics/hybrid_semantic.py","topics/supervised_semantic.py","topics/topic_engine.py")
    return sha(canonical({p:sha((ROOT/p).read_bytes()) for p in names}).encode())
def notes_snapshot(draft,notes):
    need(isinstance(notes,dict) and set(notes)=={"quran","hadith"} and all(isinstance(x,str) and x.isascii() and 1<=len(x)<=110 for x in notes.values()),"SEMANTIC_NOTES")
    prose=full_prose(draft["writer"],notes)
    return {"version":1,"notes":notes,"draft_sha256":sha(canonical(draft).encode()),"text_sha256":sha(prose.encode()),"classifier_sha256":fingerprint()}
def bound_text(draft,report,*,current_policy=False):
    snap=report["semantic_snapshot"]
    need(snap["version"]==1 and snap["draft_sha256"]==report["draft_sha256"]==sha(canonical(draft).encode()),"SEMANTIC_SNAPSHOT_DRAFT")
    fresh=notes_snapshot(draft,snap["notes"])
    need(fresh["text_sha256"]==snap["text_sha256"]==report["semantic_text_sha256"],"SEMANTIC_SNAPSHOT_TEXT")
    if current_policy:need(fresh["classifier_sha256"]==snap["classifier_sha256"],"SEMANTIC_POLICY_CHANGED")
    return full_prose(draft["writer"],snap["notes"])
def recheck(query,draft,report,hist,vector):
    if "semantic_snapshot" not in report:
        return "LEGACY_CONTRACT"
    from phase25_hybrid_diagnostic import historical_prose
    text=bound_text(draft,report,current_policy=True)
    need(report["model"]==MODELS["embedding"] and report["decision"]=="PASS","SCREEN_EVIDENCE")
    need(report.get("embedding")==vector,"SCREEN_VECTOR_BINDING")
    need(report["history_ids"]==[h["post_id"] for h in hist] and len(report["comparisons"])==len(hist),"SCREEN_HISTORY")
    byid={r["post_id"]:r for r in report["comparisons"]}
    need(len(byid)==len(hist),"SCREEN_COMPARISON_DUPLICATE")
    review,hard=daily_thresholds()
    for h in hist:
        rows=query("SELECT embedding_model,embedding_json FROM post_topic_metadata WHERE post_id=?",[h["post_id"]])
        need(len(rows)==1 and rows[0]["embedding_model"]==MODELS["embedding"],"HISTORY_MODEL")
        old=validate_vectors({"data":[json.loads(rows[0]["embedding_json"])]},1)[0]
        score=round(cosine(vector,old),6)
        verdict,overlap=decide(score,review,hard,text,historical_prose(query,h))
        r=byid.get(h["post_id"],{})
        need(verdict=="PASS" and r.get("decision")==verdict and r.get("score")==score and r.get("concept_overlap")==overlap and r.get("hybrid_policy")=="CONSERVATIVE_CONCEPT_V1","HYBRID_RECHECK")
    return "PASS"
