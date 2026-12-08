"""Read-only shadow integration on genuine stored drafts, vectors and screen results.
Reconstructed snapshots are temporary tests, never new publication evidence."""
import copy,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for f in ("scripts","topics","editorial","research","visual"):sys.path.insert(0,str(ROOT/f))
from phase9_daily import canonical,sha,SmokeError
from phase6_registry_plan import history
from phase16_semantic import validate_vectors
from phase28_memory import daily_thresholds,notes_snapshot,recheck
from phase25_hybrid_diagnostic import historical_prose
from phase28_readiness import stored_replay
from phase3_cloudflare import secret
from phase6_seed_d1 import find_db,remote
from hybrid_semantic import decide
from topic_engine import cosine
def need(ok,reason):
    if not ok:raise SmokeError(reason)
def one(query,sql,params):
    rows=query(sql,params);need(len(rows)==1,"REPLAY_EVIDENCE_MISSING");return json.loads(rows[0]["detail"])
def rejects(query,draft,report,hist,vector):
    try:recheck(query,draft,report,hist,vector)
    except SmokeError:return True
    return False
def run(query):
    review,hard=daily_thresholds()
    prior=stored_replay(query);hist=history(query);byid={h["post_id"]:h for h in hist}
    rows=sorted((h for h in hist if h["post_id"]!="FIRST-2026-12-05-IBADAT-06"),key=lambda h:h["publish_date"])[-2:]
    verified=0;negative=0;exact=0
    for h in rows:
        date=h["publish_date"]
        from daily_backup import candidate_rows
        records=candidate_rows(query,date)
        need(len(records)==1,"REPLAY_ACTIVE_DRAFT_MISSING")
        draft=json.loads(records[0]["detail"])
        screen=one(query,"SELECT detail FROM execution_logs WHERE stage='PHASE18_DAILY_SEMANTIC' AND outcome='SCREEN_PASS' AND json_extract(detail,'$.date')=?",[date])
        need(sha(canonical(draft).encode())==screen["draft_sha256"],"DRAFT_BINDING")
        notes=json.loads((ROOT/"config/phase15_review.json").read_text())["visual_summaries"].get(draft["topic_id"],{"quran":"Asal ayat ka matn aur tarjuma parhein.","hadith":"Asal hadith aur uska hawala parhein."})
        if draft.get("source_pair_origin"):notes={"quran":"Asal ayat ka matn aur tarjuma parhein.","hadith":"Asal hadith aur uska hawala parhein."}
        temporary=copy.deepcopy(screen)
        if "semantic_snapshot" not in temporary:temporary["semantic_snapshot"]=notes_snapshot(draft,notes)
        old=[byid[x] for x in screen["history_ids"]]
        vector=validate_vectors({"data":[screen["embedding"]]},1)[0]
        # Legacy screens predate concept annotations. Derive them only inside this
        # temporary shadow object from genuine saved scores and exact historical text.
        # Never modify historical receipts or count this as a new live screen.
        if "semantic_snapshot" not in screen:
            current=historical_prose(query,h)
            for comparison in temporary["comparisons"]:
                decision,overlap=decide(comparison["score"],review,hard,current,historical_prose(query,byid[comparison["post_id"]]))
                need(decision==comparison["decision"]=="PASS","LEGACY_REPLAY_DECISION")
                comparison.setdefault("concept_overlap",overlap)
                comparison.setdefault("hybrid_policy","CONSERVATIVE_CONCEPT_V1")
        need(recheck(query,draft,temporary,old,vector)=="PASS","SHADOW_INTEGRATION")
        verified+=1
        for k in ("draft_sha256","semantic_text_sha256"):
            bad=copy.deepcopy(temporary);bad[k]="0"*64
            need(rejects(query,draft,bad,old,vector),"TAMPER_NOT_REJECTED");negative+=1
        bad=copy.deepcopy(temporary);bad["semantic_snapshot"]["classifier_sha256"]="0"*64
        need(rejects(query,draft,bad,old,vector),"POLICY_TAMPER_NOT_REJECTED");negative+=1
        bad=copy.deepcopy(temporary);bad["semantic_snapshot"]["notes"]["quran"]="Badla hua original note."
        need(rejects(query,draft,bad,old,vector),"NOTE_TAMPER_NOT_REJECTED");negative+=1
        bad=copy.deepcopy(temporary);bad["decision"]="HOLD"
        need(rejects(query,draft,bad,old,vector),"HOLD_NOT_REJECTED");negative+=1
        bad=copy.deepcopy(temporary);bad["embedding"]=list(vector);bad["embedding"][0]+=1
        need(rejects(query,draft,bad,old,vector),"VECTOR_TAMPER_NOT_REJECTED");negative+=1
        if old:
            need(rejects(query,draft,temporary,old[:-1],vector),"MISSING_HISTORY_NOT_REJECTED");negative+=1
            bad=copy.deepcopy(temporary);bad["comparisons"][0]["score"]=-1 if bad["comparisons"][0]["score"]!=-1 else 1
            need(rejects(query,draft,bad,old,vector),"SCORE_TAMPER_NOT_REJECTED");negative+=1
        text=historical_prose(query,h)
        verdict,_=decide(round(cosine(vector,vector),6),review,hard,text,text)
        need(verdict=="REJECT","EXACT_REAL_PROSE_COPY");exact+=1
    need(verified>0,"NO_ACTUAL_DRAFT")
    return {"scope":"READ_ONLY_SHADOW_INTEGRATION_ON_STORED_LIVE_EVIDENCE","stored_screen_replay":prior["stored_replay"],"actual_drafts_replayed":verified,"negative_integrity_cases_rejected":negative,"exact_real_prose_copy_rejections":exact,"ai_calls":0,"new_live_screen_created":False,"publication_changes":False,"production_autonomous_calibrated":False}
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    def query(sql,params=None):
        need(sql.lstrip().upper().startswith("SELECT"),"READ_ONLY")
        return remote(db,token,sql,params)
    print("PHASE28 INTEGRATION_REPLAY "+canonical(run(query)),flush=True)
if __name__=="__main__":main()
