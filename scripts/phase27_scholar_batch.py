"""Owner-supplied review intake; provider-page canonical confirmation + pinned source gates."""
import json,re,sys,unicodedata
from pathlib import Path
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial","research"):sys.path.insert(0,str(ROOT/f))
from phase27_approved import digest,need,verified_candidate
from phase27_database import queue
from phase27_verification import verify,rights_ok
from phase27_review_intake import admit
from phase9_daily import canonical,sha
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret
from source_common import http
from hadith_source import fetch_pair,sahih_gate
from phase27_verification import canonical_candidates
STAGE="PHASE27_SCHOLAR_SOURCE_EVIDENCE"
class Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.parts=[];self.skip=0
    def handle_starttag(self,t,a):
        if t in ("script","style","noscript"):self.skip+=1
    def handle_endtag(self,t):
        if t in ("script","style","noscript") and self.skip:self.skip-=1
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)
def page_refs(raw):
    p=Visible();p.feed(raw.decode("utf-8"));text=" ".join(p.parts)
    text="".join(c for c in unicodedata.normalize("NFKD",text) if unicodedata.category(c)!="Mn")
    text=text.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹","01234567890123456789"))
    text=re.sub(r"[\u200b-\u200f\u202a-\u202e]","",text)
    # exact publisher collection labels, not arbitrary page numbers or commentary.
    refs=set()
    for name,n in re.findall(r"صحيح\s+(البخاري|مسلم)\s*[:：]\s*([1-9][0-9]{0,5})(?![0-9/])",text):
        refs.add(("bukhari" if name=="البخاري" else "muslim")+":"+n)
    for name,n in re.findall(r"sahih\s+(?:al[-\s]*)?(bukhari|muslim)\s*[-:–—]\s*([1-9][0-9]{0,5})(?![0-9/])",text,re.I):refs.add(name.lower()+":"+n)
    return refs
def page_confirm(hid,expected,fetch=http):
    need(re.fullmatch(r"[1-9][0-9]{0,8}",hid) is not None,"INVALID_PROVIDER_ID")
    url="https://hadeethenc.com/en/browse/hadith/"+hid
    raw=fetch(url,headers={"Accept":"text/html"},attempts=2)
    refs=page_refs(raw)
    if refs!={expected}:
        # The same exact record may expose collection metadata in the API reference field.
        # No inferred ID: require the explicit publisher label and reject contradictions.
        record=fetch_pair(hid);sahih_gate(record)
        api_refs=canonical_candidates(record["reference"])|canonical_candidates(record["attribution"])
        print("PHASE27 PAGE_DIAGNOSTIC "+hid+" page_match="+str(expected in refs)+" page_count="+str(len(refs))+" api_match="+str(expected in api_refs)+" api_count="+str(len(api_refs)),flush=True)
        need(api_refs=={expected} and not (refs-{expected}),"PROVIDER_PAGE_CANONICAL_MISMATCH")
    return {"url":url,"canonical_id":expected,"label_sha256":sha(expected.encode()),"method":"EXACT_PROVIDER_WEB_COLLECTION_LABEL"}
def config():
    cfg=json.loads((ROOT/"config/phase27_scholar_report.json").read_text())
    need(cfg["scope"]=="OWNER_SUPPLIED_SCHOLAR_REPORT_2026_12_06" and cfg["reviewer_identity_independently_verified"] is False and len(cfg["records"])==22,"REPORT_SCOPE")
    return cfg
def run(query,verify_fn=verify,page_fn=page_confirm):
    need(rights_ok(query),"RIGHTS_HOLD")
    cfg=config();rows=queue(query);byhid={(r["detail"]["candidate"]["hadith_provider_id"],r["detail"]["candidate"]["ayah_id"]):r for r in rows}
    records=cfg["records"];need(len({r["lead_id"] for r in records})==22 and len({r["hadith_provider_id"] for r in records})==22,"DUPLICATE_LEAD")
    counts={};selected=[]
    for lead in records:
        if lead["tier"]==3:
            counts["HOLD_REMAP"]=counts.get("HOLD_REMAP",0)+1;continue
        row=byhid.get((lead["hadith_provider_id"],lead["ayah_id"]))
        need(row is not None,"CANDIDATE_MISSING")
        c=row["detail"]["candidate"]
        need(all(c[k]==lead[k] for k in ("topic_id","ayah_id","hadith_provider_id")) and c.get("research_lead",{}).get("canonical_id")==lead["canonical_lead"],"REPORT_CANDIDATE_MISMATCH")
        selected.append((lead,row,c))
    def check(item):
        lead,row,c=item
        try:ev=verify_fn(c,query)
        except Exception as e:return item,None,None,"HOLD_PINNED_SOURCE_"+type(e).__name__
        if ev.get("canonical_id") not in (None,lead["canonical_lead"]):return item,None,None,"HOLD_API_CANONICAL_CONFLICT"
        try:page=page_fn(c["hadith_provider_id"],lead["canonical_lead"])
        except Exception as e:return item,None,None,"HOLD_PROVIDER_PAGE_"+type(e).__name__
        return item,ev,page,"VERIFIED"
    with ThreadPoolExecutor(max_workers=3) as pool:
        for item,ev,page,status in pool.map(check,selected):
            lead,row,c=item;key=row["run_id"]
            if status=="VERIFIED":
                data={"candidate_sha256":digest(row["detail"]),"report_record_sha256":digest(lead),"source_evidence":ev,"page":page,"reviewer_identity_independently_verified":False}
                detail=canonical(data)
                query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'VERIFIED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)",[key,STAGE,detail,key,STAGE])
                need(query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=?",[key,STAGE])==[{"outcome":"VERIFIED","detail":detail}],"SCHOLAR_EVIDENCE_READBACK")
                _,bound=verified_candidate(query,key)
                review={"candidate_run_id":key,"verification_sha256":digest(bound),"decision":"APPROVED","reviewer_id":"owner-supplied-report-20261206","reviewed_at":"2026-12-06T00:00:00Z","canonical_id":lead["canonical_lead"],"relationship_kind":"THEMATIC","reviewed_brief":lead["reviewed_brief"],"evidence_links":[lead["quran_url"],"https://hadeethenc.com/ar/browse/hadith/"+lead["hadith_provider_id"],page["url"]]}
                try:
                    # Fresh pinned check was just performed by check(); evidence-bound replay only.
                    admit(query,review,verify_fn=lambda *_:ev);status="ADMITTED"
                except Exception as e:status="HOLD_ADMISSION_"+type(e).__name__
            counts[status]=counts.get(status,0)+1
            print("PHASE27 SCHOLAR "+lead["hadith_provider_id"]+" "+status,flush=True)
    from phase27_approved import available_pairs
    from phase14_generation import settings
    result={"counts":counts,"eligible_unused_pairs":len(available_pairs(query,settings()["candidate_seeds"])),"identity_independently_verified":False}
    print("PHASE27 SCHOLAR_BATCH "+canonical(result),flush=True)
    return result
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    run(lambda sql,params=None:remote(db,token,sql,params))
if __name__=="__main__":main()
