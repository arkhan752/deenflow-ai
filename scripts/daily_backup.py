"""Select one different source pair after a semantic hold or verified layout overflow. Keep earlier evidence."""
import json
from phase9_daily import canonical, sha, SmokeError
from phase9_inference import MODELS
from phase6_registry_plan import history
from phase16_semantic import full_prose, validate_vectors
from phase23_source_library import eligible_topics
from topic_engine import load_library, select_daily, cosine
from hybrid_semantic import concepts
from phase25_hybrid_diagnostic import historical_prose

def candidate_rows(query,date):
    # A backup supersedes only its specific private draft, never a reservation.
    rows=query("""SELECT stage,detail FROM execution_logs WHERE stage IN
      ('PHASE14_PRIVATE_GENERATION','DAILY_BACKUP_DRAFT') AND outcome='DRAFT_REVIEW_REQUIRED'
      AND json_extract(detail,'$.date')=? ORDER BY log_id LIMIT 3""",[date])
    if len(rows)==2:
        original,backup=rows
        if (original["stage"]!="PHASE14_PRIVATE_GENERATION" or backup["stage"]!="DAILY_BACKUP_DRAFT"
                or json.loads(backup["detail"]).get("replaces_sha256")!=sha(canonical(json.loads(original["detail"])).encode())):
            raise SmokeError("BACKUP_BINDING")
        return [backup]
    if len(rows)==1 and rows[0].get("stage")=="DAILY_BACKUP_DRAFT":
        raise SmokeError("BACKUP_WITHOUT_ORIGINAL")
    return rows

def review_key(date,draft):
    return "PHASE15-"+date+("-alternate" if draft.get("replaces_sha256") else "")

def candidate_batches(choices):
    # Preserve the first batch and its evidence binding; one additional bounded batch.
    return [choices[i:i+8] for i in (0,8) if choices[i:i+8]]

def layout_overflow(reason):
    return isinstance(reason,str) and (reason=="Premium evidence overflow; do not truncate" or reason in (
        "Text overflow at minimum font size: title",
        "Text overflow at minimum font size: summary",
        "Text overflow at minimum font size: understanding",
        "Text overflow at minimum font size: introduction",
        "Text overflow at minimum font size: summary_quran",
        "Text overflow at minimum font size: summary_hadith",
        "Text overflow at minimum font size: action_1",
        "Text overflow at minimum font size: action_2",
        "Text overflow at minimum font size: action_3",
        "Text overflow at minimum font size: cta",
        "Text overflow at minimum font size: footnotes",
        "Text overflow at minimum font size: reference",
        "Text overflow at minimum font size: arabic",
        "Text overflow at minimum font size: urdu"))

def caption_fits(writer,seed):
    from caption_format import format_reader_caption,verified_collection_reference
    ref=verified_collection_reference(seed["canonical_id"],seed["collection_reference"],seed["ayah_id"])
    try:
        format_reader_caption(writer,{"id":seed["ayah_id"]},{"reference":ref})
    except ValueError as exc:
        if not str(exc).startswith("CAPTION_STYLE:"):raise
        return False
    return True

def dynamic_backup_pool(query,date,original,hist,enabled,rows,past,seen_topics,section="writers",pairs=None):
    from phase15_review import summaries
    from phase14_generation import proposal
    from phase27_approved import approved_pairs
    import pathlib
    cfg_path=pathlib.Path(__file__).resolve().parents[1]/"config/dynamic_backup_writers.json"
    if not cfg_path.is_file():return []
    if section=="reserve":
        writers=json.loads(cfg_path.with_name("reserve_drafts.json").read_text(encoding="utf-8"))
    else:
        writers=json.loads(cfg_path.read_text(encoding="utf-8")).get(section,{})
    out=[]
    picked_topics=set(seen_topics)
    for topic,seed in (approved_pairs(query) if pairs is None else pairs):
        aid=seed.get("approval_id")
        if not aid or aid not in writers:continue
        if topic==original["topic_id"] or topic not in enabled or topic in picked_topics:continue
        entry=writers[aid]
        if entry.get("topic_id")!=topic or entry.get("ayah_id")!=seed["ayah_id"] or entry.get("hadith_provider_id")!=seed["hadith_provider_id"]:continue
        lib=[{**t,"enabled":t["topic_id"]==topic} for t in rows]
        if select_daily(date,lib,hist,"backup-"+date,history_complete=True)["status"]!="SELECTED":continue
        a,hid,w=proposal({"ayah_id":seed["ayah_id"],"hadith_provider_id":seed["hadith_provider_id"],"writer":entry["writer"]},seed)
        if not caption_fits(w,seed):continue
        notes=summaries({"topic_id":topic,"source_pair_origin":aid},seed)
        prose=full_prose(w,notes)
        if any(concepts(prose)&concepts(text) for text in past):continue
        picked_topics.add(topic)
        out.append((topic,seed,w,notes,prose))
        if len(out)>=8:break
    return out

def critic_failed(query,date,original,digest):
    # The Phase15 critic is one-shot per draft by design. Its HOLD/REJECT must
    # permit the single bounded alternate, otherwise the date deadlocks:
    # critic locked, semantic screen missing PROSE_PASS, release never READY.
    rows=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage='PHASE15_CRITIC' ORDER BY log_id DESC LIMIT 1",[review_key(date,original)])
    if len(rows)!=1 or rows[0]["outcome"] not in ("HOLD","REJECT"):return False
    try:return json.loads(rows[0]["detail"]).get("draft_sha256")==digest
    except Exception:return False
def needs_alternate(query,date,original,digest):
    held=query("""SELECT outcome FROM execution_logs WHERE stage='PHASE18_DAILY_SEMANTIC'
        AND json_extract(detail,'$.draft_sha256')=? AND outcome IN ('SCREEN_HOLD','SCREEN_REJECT')
        AND json_extract(detail,'$.date')=?""",[digest,date])
    if held:return True
    layout=query("""SELECT outcome,detail FROM execution_logs WHERE run_id=?
        AND stage='PHASE15_RENDER' ORDER BY log_id DESC LIMIT 1""",[review_key(date,original)])
    if len(layout)==1 and layout[0]["outcome"]=="HOLD":
        failure=json.loads(layout[0]["detail"])
        if failure.get("draft_sha256")==digest and layout_overflow(failure.get("reason")):return True
    return critic_failed(query,date,original,digest)
def batch_vectors(query,budget,model,texts,key):
    # Cache only embeddings. Recompute similarity against current history on every run.
    binding=sha(canonical([model,texts]).encode())
    prior=query("""SELECT detail FROM execution_logs WHERE stage='BACKUP_VECTORS'
                   AND outcome='VERIFIED' AND json_extract(detail,'$.binding')=?
                   AND julianday(created_at)>=julianday('now','-7 days')
                   ORDER BY log_id DESC LIMIT 1""",[binding])
    if prior:
        stored=json.loads(prior[0]["detail"])
        if stored["binding"]!=binding:raise SmokeError("BACKUP_POOL_CHANGED")
        return validate_vectors({"data":stored["vectors"]},len(texts))
    batch=validate_vectors(budget("embedding",model,{"text":texts}),len(texts))
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,'BACKUP_VECTORS','VERIFIED',?)",
          [key+"-"+binding[:16],canonical({"binding":binding,"vectors":batch})])
    return batch

def prepare(query,date,original,digest,budget):
    from phase15_review import generation_settings, summaries, quran, hadith, metadata, render_once
    from phase14_generation import proposal, format_reader_caption
    from caption_format import verified_collection_reference
    from PIL import Image
    import tempfile
    from pathlib import Path
    if original.get("replaces_sha256"):return
    # A semantic hold, a deterministic layout failure, or a failed one-shot
    # critic each permit a single independently screened alternate. Never
    # bypass the failed evidence or regenerate its source.
    if not needs_alternate(query,date,original,digest):return
    hist=history(query)
    if any(r["state"]!="PUBLISHED" or r["publish_date"]==date for r in hist):raise SmokeError("HISTORY_UNCERTAIN")
    seeds=generation_settings()["candidate_seeds"]
    unused=eligible_topics(query,seeds)
    enabled={r["topic_id"] for r in query("SELECT topic_id FROM topics WHERE enabled=1")}
    rows=load_library()
    past=[historical_prose(query,r) for r in hist]
    vectors=[]
    for r in hist:
        stored=query("SELECT embedding_model,embedding_json FROM post_topic_metadata WHERE post_id=?",[r["post_id"]])
        if len(stored)!=1 or stored[0]["embedding_model"]!=MODELS["embedding"]:raise SmokeError("HISTORY_MODEL")
        vectors.append(validate_vectors({"data":[json.loads(stored[0]["embedding_json"])]},1)[0])
    choices=[]
    for topic in sorted(unused & enabled):
        if topic==original["topic_id"]:continue
        seed=seeds[topic]
        if not seed.get("fallback_writer"):continue
        lib=[{**t,"enabled":t["topic_id"]==topic} for t in rows]
        if select_daily(date,lib,hist,"backup-"+date,history_complete=True)["status"]!="SELECTED":continue
        a,hid,w=proposal({"ayah_id":seed["ayah_id"],"hadith_provider_id":seed["hadith_provider_id"],"writer":seed["fallback_writer"]},seed)
        if not caption_fits(w,seed):continue
        notes=summaries({"topic_id":topic},seed)
        prose=full_prose(w,notes)
        if any(concepts(prose)&concepts(text) for text in past):continue
        choices.append((topic,seed,w,notes,prose))
    batches=candidate_batches(choices)
    model=MODELS["embedding"]
    # First existing cache remains valid. A second distinct pool uses the
    # same free-plan and account-quota guard.
    key="BACKUP-"+date+"-"+digest[:16]
    pools=[(batch_number,b,key if batch_number==0 else key+"-batch2") for batch_number,b in enumerate(batches)]
    from phase27_approved import approved_pairs
    approved=approved_pairs(query)
    available=eligible_topics(query,{s["approval_id"]:s for _,s in approved})
    pairs=[(t,s) for t,s in approved if s["approval_id"] in available]
    pool3=dynamic_backup_pool(query,date,original,hist,enabled,rows,past,[c[0] for c in choices],pairs=pairs)
    if pool3:pools.append((2,pool3,key+"-batch3"))
    pool4=dynamic_backup_pool(query,date,original,hist,enabled,rows,past,[c[0] for c in choices]+[c[0] for c in pool3],section="writers_batch4",pairs=pairs)
    if pool4:pools.append((3,pool4,key+"-batch4"))
    reserve=dynamic_backup_pool(query,date,original,hist,enabled,rows,past,[],section="reserve",pairs=pairs)
    if reserve:pools.insert(0,(4,reserve,key+"-reserve"))
    if not pools:raise SmokeError("NO_DISTINCT_BACKUP")
    for _,choices_batch,vector_key in pools:
        texts=[c[-1] for c in choices_batch]
        batch=batch_vectors(query,budget,model,texts,vector_key)
        ranked=sorted((max((round(cosine(v,h),6) for h in vectors),default=0),i) for i,v in enumerate(batch))
        from background import VisualError
        from phase28_memory import daily_thresholds
        review,_=daily_thresholds()
        print("BACKUP_SCREEN",len(batch),"candidates",sum(score<review for score,_ in ranked),"below threshold")
        for score,i in ranked:
            if score>=review:break
            topic,seed,w,notes,prose=choices_batch[i]
            a,hid=seed["ayah_id"],seed["hadith_provider_id"]
            q,h=quran(*map(int,a.split(":"))),hadith(hid)
            meta=metadata(q,h,a,hid,seed)
            if seed.get("approval_id") and meta!=seed["verified_source_metadata"]:
                raise SmokeError("SOURCE_CHANGED")
            display_ref=verified_collection_reference(seed["canonical_id"], seed.get("collection_reference") or seed["canonical_id"], a)
            disp={**h,"reference":display_ref,"canonical_id":seed["canonical_id"]}
            d={"date":date,"topic_id":topic,"writer":w,"source_metadata":meta,"caption_preview":format_reader_caption(w,q,disp),
               "alias_status":"VERIFIED","prose_critic":"PENDING_PHASE15","relationship_status":"PENDING","production_gates":"HOLD",
               "scope":"PRIVATE_REVIEW_ONLY","publishable":False,"replaces_sha256":digest,
               "backup_vector":{"model":model,"text_sha256":sha(prose.encode()),"embedding":batch[i]}}
            if seed.get("approval_id"):d["source_pair_origin"]=seed["approval_id"]
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    render_once(q,h,d,notes,Image.new("RGB",(1080,1350),"#12382d"),Path(tmp))
            except VisualError as error:
                if not layout_overflow(str(error)):raise
                print("BACKUP_LAYOUT_HOLD",topic)
                continue
            query("""INSERT INTO execution_logs(run_id,stage,outcome,detail)
                SELECT ?,'DAILY_BACKUP_DRAFT','DRAFT_REVIEW_REQUIRED',?
                WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='DAILY_BACKUP_DRAFT')
                AND NOT EXISTS(SELECT 1 FROM posts WHERE publish_date=? OR state IN ('PUBLISHING','PUBLISH_UNCERTAIN'))""",[key,canonical(d),key,date])
            return
    raise SmokeError("NO_RENDERABLE_DISTINCT_BACKUP")
