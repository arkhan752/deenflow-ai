"""Phase 6 deterministic, auditable topic selection. No source text or publication."""
import datetime as dt
import hashlib
import json
import math
import random
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
class Hold(Exception): pass
def digest(v):
    return hashlib.sha256(json.dumps(v,sort_keys=True,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()
def day(v):
    try:
        d=dt.date.fromisoformat(v)
        if d.isoformat()!=v: raise ValueError()
        return d
    except (ValueError,TypeError): raise Hold("Invalid calendar date") from None
def load_library():
    rows=json.loads((ROOT/"data/topics/seed_topics.json").read_text())["topics"]
    validate_library(rows)
    return rows
def validate_library(rows):
    if not isinstance(rows,list) or len(rows)!=50: raise Hold("Expected 50 initial topics")
    ids=set();titles=set()
    for row in rows:
        for k in ("topic_id","category","concept_id","title","research_objective"):
            if not isinstance(row.get(k),str) or not row[k].strip() or not row[k].isascii():raise Hold("Invalid topic field")
        if not re.fullmatch("[a-z0-9-]+",row["topic_id"]) or not re.fullmatch("[a-z0-9-]+",row["concept_id"]):raise Hold("Invalid topic ID")
        title=row["title"].casefold()
        if row["topic_id"] in ids or title in titles:raise Hold("Duplicate library topic")
        ids.add(row["topic_id"]);titles.add(title)
    return rows
def cosine(a,b):
    if not isinstance(a,list) or not isinstance(b,list) or len(a)!=len(b) or not a or len(a)>4096:raise Hold("Embedding shape mismatch")
    if any(type(x) not in (float,int) or not math.isfinite(x) for x in a+b):raise Hold("Invalid embedding")
    an=math.sqrt(sum(x*x for x in a));bn=math.sqrt(sum(x*x for x in b))
    if not math.isfinite(an) or not math.isfinite(bn) or not an or not bn:raise Hold("Invalid embedding norm")
    return max(-1.0,min(1.0,sum(x*y for x,y in zip(a,b))/(an*bn)))
def semantic_gate(vector,history_vectors,expected_count,model,calibrated=False):
    # All published rows must be represented, not just the last 30.
    if not calibrated: return {"status":"HOLD","reason":"THRESHOLDS_NOT_CALIBRATED"}
    if type(expected_count) is not int or expected_count<0 or len(history_vectors)!=expected_count: return {"status":"HOLD","reason":"INCOMPLETE_SEMANTIC_HISTORY"}
    try:
        cosine(vector,vector)
        scores=[]
        seen=set()
        for h in history_vectors:
            if h.get("model")!=model or not h.get("post_id") or h["post_id"] in seen:raise Hold("Embedding model/history mismatch")
            seen.add(h["post_id"]);scores.append(cosine(vector,h["vector"]))
    except (Hold,KeyError,TypeError,OverflowError):
        return {"status":"HOLD","reason":"SEMANTIC_CHECK_FAILED"}
    best=max(scores,default=-1.0)
    return {"status":"REJECT" if best>=.82 else "HOLD" if best>=.75 else "PASS","max_similarity":best,"compared":expected_count}
def select_daily(target_date,library,history,seed,*,history_complete=False,planned_category=None):
    d=day(target_date)
    if not history_complete: return {"status":"HOLD","reason":"INCOMPLETE_HISTORY"}
    validate_library(library)
    if not isinstance(seed,str) or not seed or len(seed)>128:raise Hold("Invalid random seed")
    recent={};concepts={};categories={};last_categories={};seen=set()
    for h in history:
        if h.get("state") not in ("PUBLISHED","RESERVED","PUBLISHING","PUBLISH_UNCERTAIN"):raise Hold("Unrecognized history state")
        if not all(isinstance(h.get(k),str) and h[k] for k in ("post_id","topic_id","concept_id","category","publish_date")) or h["post_id"] in seen:raise Hold("Incomplete or duplicate history")
        seen.add(h["post_id"]);age=abs((d-day(h["publish_date"])).days)
        if age==0:return {"status":"SKIP_POST","reason":"DATE_ALREADY_LOCKED"}
        recent[h["topic_id"]]=min(age,recent.get(h["topic_id"],10**9))
        concepts[h["concept_id"]]=min(age,concepts.get(h["concept_id"],10**9))
        categories[h["category"]]=categories.get(h["category"],0)+1
        if age<=7:last_categories[h["category"]]=last_categories.get(h["category"],0)+1
    pool=[];rejected={}
    for t in sorted(library,key=lambda x:x["topic_id"]):
        reasons=[]
        if t.get("enabled",True) is not True:reasons.append("DISABLED")
        if planned_category and t["category"]!=planned_category:reasons.append("OUTSIDE_CATEGORY_SEQUENCE")
        if recent.get(t["topic_id"],999)<7:reasons.append("TOPIC_COOLDOWN")
        if concepts.get(t["concept_id"],999)<14:reasons.append("CONCEPT_COOLDOWN")
        if reasons:rejected[t["topic_id"]]=reasons
        else:
            weight=1/((1+categories.get(t["category"],0))*(1+last_categories.get(t["category"],0)))
            pool.append({"topic_id":t["topic_id"],"weight":weight})
    audit={"target_date":target_date,"seed":seed,"candidate_pool":pool,"rejection_reasons":rejected,"history_digest":digest(history)}
    if not pool:return {"status":"SKIP_POST",**audit,"reason":"EMPTY_ELIGIBLE_POOL"}
    rng=random.Random(int(hashlib.sha256((target_date+":"+seed).encode()).hexdigest(),16))
    chosen=rng.choices(pool,weights=[p["weight"] for p in pool],k=1)[0]["topic_id"]
    topic=next(t for t in library if t["topic_id"]==chosen)
    return {"status":"SELECTED",**audit,"selected_topic":topic,"publishable":False}
def validate_ai_choice(raw,selection):
    """AI may propose only an existing eligible topic ID, not scripture."""
    try: obj=json.loads(raw)
    except (TypeError,ValueError):raise Hold("Invalid AI selection JSON") from None
    if selection.get("status")!="SELECTED" or not isinstance(obj,dict) or set(obj)!={"topic_id","research_objective"}:raise Hold("Unexpected AI selection schema")
    if obj["topic_id"] not in {p["topic_id"] for p in selection["candidate_pool"]}:raise Hold("AI chose ineligible topic")
    objective=obj["research_objective"]
    if not isinstance(objective,str) or not objective.strip() or len(objective)>250 or not objective.isascii() or re.search(r"\d+\s*:\s*\d+",objective):
        raise Hold("Invalid research objective")
    # Objective is unverified planning text only; cannot alter reference gate.
    return {"topic_id":obj["topic_id"],"research_objective":objective,"status":"REVIEW_REQUIRED","publishable":False}
def reference_gate(ayah_ids,hadith_source_id,hadith_record_id,aliases,used_ayahs,used_hadiths,*,history_complete=False,source_verified=False,relevance_verified=False):
    if not history_complete or not source_verified or not relevance_verified:return {"status":"HOLD","reason":"SOURCE_HISTORY_OR_RELEVANCE_UNVERIFIED"}
    if not isinstance(ayah_ids,list) or not ayah_ids or len(set(ayah_ids))!=len(ayah_ids) or any(not isinstance(x,str) or not re.fullmatch(r"[1-9]\d{0,2}:[1-9]\d{0,2}",x) for x in ayah_ids):
        return {"status":"REJECT","reason":"INVALID_AYAH_IDS"}
    alias=aliases.get((hadith_source_id,hadith_record_id))
    if not isinstance(alias,dict) or alias.get("status")!="VERIFIED" or not alias.get("canonical_id") or not alias.get("collection_reference") or not alias.get("evidence_id"):
        return {"status":"HOLD","reason":"CANONICAL_ALIAS_UNVERIFIED"}
    if set(ayah_ids)&set(used_ayahs) or alias["canonical_id"] in used_hadiths:
        return {"status":"REJECT","reason":"LIFETIME_REFERENCE_DUPLICATE"}
    return {"status":"PASS","canonical_id":alias["canonical_id"],"publishable":False}
def visual_gate(target_date,visual_sha256,history,*,history_complete=False):
    if not history_complete:return "HOLD"
    if not isinstance(visual_sha256,str) or not re.fullmatch("[a-f0-9]{64}",visual_sha256):return "HOLD"
    d=day(target_date)
    for row in history:
        if not row.get("visual_sha256"):return "HOLD"
        if abs((d-day(row["publish_date"])).days)<=1 and row["visual_sha256"]==visual_sha256:return "REJECT"
    return "PASS"
