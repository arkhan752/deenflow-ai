"""Approved D1 source pool. Discovery/recheck records alone are never eligible.
An explicitly supplied qualified-review record and exact source evidence are required.
No automatic assertion of reviewer identity or authority.
"""
import datetime as dt,json,re
from phase9_daily import canonical,sha,SmokeError
STAGE="PHASE27_PAIR_APPROVAL"
SOURCE="hadeethenc-urdu-v1.36.0"
def need(condition,reason):
    if not condition:raise SmokeError(reason)
def digest(x):return sha(canonical(x).encode())
def verified_candidate(query,key):
    need(isinstance(key,str) and re.fullmatch(r"SOURCE27-[0-9a-f]{32}",key),"CANDIDATE_ID")
    rows=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage='PHASE27_SOURCE_CANDIDATE'",[key])
    need(len(rows)==1,"CANDIDATE_MISSING")
    base=json.loads(rows[0]["detail"])
    need(base.get("publishable") is False,"CANDIDATE_SCOPE")
    scholarly=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage='PHASE27_SCHOLAR_SOURCE_EVIDENCE'",[key])
    if scholarly:
        need(len(scholarly)==1 and scholarly[0]["outcome"]=="VERIFIED","SCHOLAR_EVIDENCE")
        packet=json.loads(scholarly[0]["detail"])
        from pathlib import Path
        cfg=json.loads((Path(__file__).resolve().parents[1]/"config/phase27_scholar_report.json").read_text())
        c=base["candidate"]
        leads=[x for x in cfg["records"] if all(x[k]==c[k] for k in ("topic_id","ayah_id","hadith_provider_id"))]
        if not leads and c.get("discovery_method")=="SCHOLAR_REPORT_RECOMMENDED_REMAP":
            from phase27_report_remap import config as remap_config
            remap=remap_config();record=remap["record"]
            need(c.get("remap_of")==remap["original_candidate_run_id"] and all(record[k]==c[k] for k in ("topic_id","ayah_id","hadith_provider_id")),"REMAP_BINDING")
            leads=[record]
        need(len(leads)==1 and leads[0]["tier"] in (1,2),"SCHOLAR_VERDICT_HOLD")
        lead=leads[0];ev=packet["source_evidence"];page=packet["page"]
        need(packet["candidate_sha256"]==digest(base) and packet["report_record_sha256"]==digest(lead) and packet["reviewer_identity_independently_verified"] is False and page=={"url":lead["provider_url"],"canonical_id":lead["canonical_lead"],"label_sha256":sha(lead["canonical_lead"].encode()),"method":"EXACT_PROVIDER_WEB_COLLECTION_LABEL"},"SCHOLAR_PACKET_BINDING")
        need(ev["source_metadata"]["ayah_id"]==c["ayah_id"] and ev["source_metadata"]["hadith_provider_id"]==c["hadith_provider_id"] and ev["source_metadata"]["grade"]=="SAHIH_SOURCE_METADATA" and ev.get("canonical_id") in (None,lead["canonical_lead"]),"SCHOLAR_SOURCE_BINDING")
        return c,{**ev,"canonical_id":lead["canonical_lead"],"canonical_evidence_status":"EXTERNAL_COLLECTION_REVIEW_REQUIRED","collection_url":page["url"],"source_evidence":ev,"scholar_guardrails":lead["scholar_guardrails"],"report_record_sha256":digest(lead),"report_reviewed_brief":lead["reviewed_brief"]}
    newer=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage='PHASE27_RECHECK_V2'",[key])
    need(len(newer)<=1,"AMBIGUOUS_RECHECK")
    if newer:
        row=newer[0];data=json.loads(row["detail"])
        need(data.get("candidate_sha256")==digest(base) and data.get("candidate")==base["candidate"] and data.get("publishable") is False,"RECHECK_BINDING")
    else:row=rows[0];data=base
    # A single explicit provider-page label can resolve a missing canonical reference.
    # This is evidence only; actual reviewed-pair intake is unchanged.
    page_rows=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage='PHASE27_PROVIDER_PAGE_EVIDENCE'",[key])
    if page_rows:
        need(len(page_rows)==1 and page_rows[0]["outcome"]=="VERIFIED","PROVIDER_PAGE_EVIDENCE")
        p=json.loads(page_rows[0]["detail"]);c=base["candidate"];e=p["source_evidence"]
        label=p["canonical_id"];url="https://hadeethenc.com/en/browse/hadith/"+c["hadith_provider_id"]
        need(p["candidate_sha256"]==digest(base) and p["url"]==url and p["method"]=="EXACT_SINGLE_PROVIDER_PAGE_LABEL" and p["label_sha256"]==sha(label.encode()) and re.fullmatch(r"(?:bukhari|muslim):[1-9][0-9]{0,5}",label) is not None,"PROVIDER_PAGE_BINDING")
        need(e["canonical_id"] in (None,label) and e["canonical_evidence_status"] in ("HOLD_MISSING_REFERENCE","EXPLICIT_SINGLE_REFERENCE") and e["source_metadata"]["ayah_id"]==c["ayah_id"] and e["source_metadata"]["hadith_provider_id"]==c["hadith_provider_id"] and e["source_metadata"]["grade"]=="SAHIH_SOURCE_METADATA","PROVIDER_SOURCE_BINDING")
        return c,{**e,"canonical_id":label,"canonical_evidence_status":"EXTERNAL_COLLECTION_REVIEW_REQUIRED","collection_url":url,"source_evidence":e}
    ev=data.get("evidence",{})
    if row["outcome"]=="HOLD_CANONICAL_REFERENCE" and ev.get("canonical_evidence_status")=="HOLD_MISSING_REFERENCE":
        packets=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage='PHASE27_CROSS_REFERENCE_REVIEW'",[key])
        need(len(packets)==1 and packets[0]["outcome"]=="HOLD_QUALIFIED_REVIEW","CROSS_REFERENCE_PACKET_MISSING")
        packet=json.loads(packets[0]["detail"])
        need(packet["candidate"]==base["candidate"] and packet["candidate_sha256"]==digest(base) and packet["verification_sha256"]==digest(ev) and packet["source_evidence"]==ev and packet["publishable"] is False and packet["independent_review"] is False,"CROSS_REFERENCE_PACKET_BINDING")
        from pathlib import Path
        cfg=json.loads((Path(__file__).resolve().parents[1]/"config/phase27_cross_reference_leads.json").read_text())
        lead=cfg["records"].get(base["candidate"]["hadith_provider_id"])
        need(lead and packet["canonical_lead"]==lead["canonical_id"] and packet["collection_url"]==lead["collection_url"] and ev["source_metadata"]["hadith_urdu_sha256"]==lead["hadith_urdu_sha256"] and ev["attribution_sha256"]==lead["attribution_sha256"],"CROSS_REFERENCE_CONFIG_BINDING")
        ev={**ev,"canonical_id":lead["canonical_id"],"canonical_evidence_status":"EXTERNAL_COLLECTION_REVIEW_REQUIRED","collection_url":lead["collection_url"],"source_evidence":ev}
    else:
        need(row["outcome"]=="HOLD_QUALIFIED_RELIGIOUS_REVIEW" and ev.get("canonical_evidence_status")=="EXPLICIT_SINGLE_REFERENCE","CANONICAL_OR_SOURCE_HOLD")
    need(re.fullmatch(r"(?:bukhari|muslim):[1-9][0-9]{0,5}",ev.get("canonical_id") or "") is not None,"CANONICAL_ID")
    return data["candidate"],ev
def validated_review(review,candidate,ev,key):
    fields={"candidate_run_id","verification_sha256","decision","reviewer_id","reviewed_at","canonical_id","relationship_kind","reviewed_brief","evidence_links"}
    need(isinstance(review,dict) and set(review)==fields,"REVIEW_SCHEMA")
    need(review["candidate_run_id"]==key and review["verification_sha256"]==digest(ev) and review["canonical_id"]==ev["canonical_id"] and review["decision"]=="APPROVED","REVIEW_BINDING")
    need(isinstance(review["reviewer_id"],str) and re.fullmatch(r"[A-Za-z0-9_.-]{2,100}",review["reviewer_id"]) is not None,"REVIEWER_ID")
    try:date=dt.datetime.fromisoformat(review["reviewed_at"].replace("Z","+00:00"))
    except (TypeError,ValueError,AttributeError):raise SmokeError("REVIEW_DATE")
    need(date.tzinfo is not None and date<=dt.datetime.now(dt.timezone.utc)+dt.timedelta(minutes=5),"REVIEW_DATE")
    b=review["reviewed_brief"]
    need(review["relationship_kind"] in ("DIRECT","THEMATIC") and isinstance(b,str) and b.isascii() and 10<=len(b)<=500 and not re.search(r"https?://|\d+\s*:\s*\d+",b),"REVIEW_BRIEF")
    links=review["evidence_links"]
    q="https://quran.com/"+candidate["ayah_id"].replace(":","/")
    h="https://hadeethenc.com/ar/browse/hadith/"+candidate["hadith_provider_id"]
    expected={q,h}
    if ev.get("canonical_evidence_status")=="EXTERNAL_COLLECTION_REVIEW_REQUIRED":expected.add(ev["collection_url"])
    need(isinstance(links,list) and set(links)==expected and len(links)==len(expected),"REVIEW_LINKS")
    if ev.get("report_record_sha256"):
        need(review["reviewed_brief"]==ev["report_reviewed_brief"] and review["reviewer_id"]=="owner-supplied-report-20261206","REPORT_BRIEF_BINDING")
    return review
def make_seed(candidate,ev,review,key):
    validated_review(review,candidate,ev,key)
    name,n=ev["canonical_id"].split(":")
    meta=ev["source_metadata"]
    need(meta.get("ayah_id")==candidate["ayah_id"] and meta.get("hadith_provider_id")==candidate["hadith_provider_id"] and meta.get("grade")=="SAHIH_SOURCE_METADATA","SOURCE_EVIDENCE")
    seed={"ayah_id":candidate["ayah_id"],"hadith_provider_id":candidate["hadith_provider_id"],"canonical_id":ev["canonical_id"],"collection_reference":("Sahih al-Bukhari" if name=="bukhari" else "Sahih Muslim")+" "+n,"collection_arabic":"البخاري" if name=="bukhari" else "مسلم","collection_number":n,"brief":review["reviewed_brief"],"evidence_links":review["evidence_links"],"relationship_kind":review["relationship_kind"],"status":"REVIEWED_DYNAMIC","approval_id":key,"review_record_sha256":digest(review),"verified_source_metadata":{**meta,"canonical_candidate":ev["canonical_id"]}}
    if ev.get("canonical_evidence_status")=="EXTERNAL_COLLECTION_REVIEW_REQUIRED":
        seed.update(reference_method="REVIEWED_EXTERNAL_COLLECTION",attribution_sha256=ev["attribution_sha256"],collection_url=ev["collection_url"])
    if ev.get("report_record_sha256"):seed.update(scholar_guardrails=ev["scholar_guardrails"],report_record_sha256=ev["report_record_sha256"])
    return seed
def approved_pairs(query):
    rows=query("SELECT run_id,detail FROM execution_logs WHERE stage=? AND outcome='APPROVED' ORDER BY log_id LIMIT 1000",[STAGE])
    need(len(rows)<1000,"APPROVED_POOL_LIMIT")
    from phase27_verification import rights_ok
    need(rights_ok(query),"SOURCE_RIGHTS_HOLD")
    seen=set();out=[]
    for row in rows:
        key=row["run_id"]
        need(key not in seen,"DUPLICATE_APPROVAL");seen.add(key)
        if query("SELECT run_id FROM execution_logs WHERE run_id=? AND stage=? AND outcome='REVOKED'",[key,STAGE]):continue
        data=json.loads(row["detail"])
        c,ev=verified_candidate(query,key)
        seed=make_seed(c,ev,data["review"],key)
        need(data.get("seed_sha256")==digest(seed) and data.get("reviewer_identity_independently_verified") is False,"APPROVAL_BINDING")
        alias=query("SELECT canonical_id,collection_reference,status,evidence_id FROM hadith_alias_registry WHERE source_id=? AND source_record_id=?",[SOURCE,seed["hadith_provider_id"]])
        if alias!=[{"canonical_id":seed["canonical_id"],"collection_reference":seed["collection_reference"],"status":"VERIFIED","evidence_id":"PHASE27-"+digest(seed)}]:continue
        out.append((c["topic_id"],seed))
    from phase29_direct_approval import admitted_pairs
    out.extend(admitted_pairs(query))
    return out
def available_pairs(query,base):
    from phase23_source_library import eligible_topics
    candidates=list(base.items())+approved_pairs(query)
    indexed={str(i):s for i,(_,s) in enumerate(candidates)}
    eligible=eligible_topics(query,indexed)
    ay=set();hid=set();can=set();out=[]
    for i,(topic,s) in enumerate(candidates):
        if str(i) not in eligible or s["ayah_id"] in ay or s["hadith_provider_id"] in hid or s["canonical_id"] in can:continue
        ay.add(s["ayah_id"]);hid.add(s["hadith_provider_id"]);can.add(s["canonical_id"]);out.append((topic,s))
    return out
def select_seed_map(query,base):
    result={}
    for topic,seed in available_pairs(query,base):result.setdefault(topic,seed)
    return result
def seed_for_draft(query,base,d):
    m=d["source_metadata"];topic=d["topic_id"]
    def same(s):return s and (s["ayah_id"],s["hadith_provider_id"],s["canonical_id"])==(m["ayah_id"],m["hadith_provider_id"],m.get("canonical_candidate"))
    marker=d.get("source_pair_origin")
    if not marker:
        s=base.get(topic)
        if same(s):return s
        if s is None and m.get("canonical_candidate") is None:return None
        raise SmokeError("LEGACY_SEED_MISMATCH")
    need(isinstance(marker,str),"DYNAMIC_ORIGIN")
    matches=[s for t,s in approved_pairs(query) if t==topic and s["approval_id"]==marker and same(s)]
    need(len(matches)==1 and m==matches[0]["verified_source_metadata"],"DYNAMIC_APPROVAL_MISSING_OR_CHANGED")
    return matches[0]
