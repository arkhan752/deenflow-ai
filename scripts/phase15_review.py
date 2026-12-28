"""Phase 15: independently critique an immutable draft, then render once.
No source text to AI, no public plaintext, no production state changes.
"""
import datetime as dt, hashlib, io, json, math, os, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("research","editorial","topics","visual"):
    sys.path.insert(0,str(ROOT/folder))
from phase9_daily import config, target_date, canonical, sha, SmokeError
from phase14_generation import metadata, settings as generation_settings, model_json
from phase9_live_budget import build
from phase9_inference import MODELS
from phase6_seed_d1 import find_db, remote
from phase3_cloudflare import secret
from phase9_review_bundle import validate_password, encrypt
from phase10_release_preflight import tanzil_notice
from verbatim_source import quran, hadith
from PIL import Image
from notice_slide import render_notice_slide
import content_engine as ce
import background, premium, renderer
from topic_engine import cosine
CRITIC="PHASE15_CRITIC"
RENDER="PHASE15_RENDER"
CHECKS=("clear_roman_urdu","consistent_with_candidate_brief","practical_actions_supported","no_unsupported_ruling","no_unsupported_tafsir","summary_not_presented_as_quote")
def settings():
    c=json.loads((ROOT/"config/phase15_review.json").read_text())
    if c["enabled"] is not True or c["publishable"] is not False or c["automatic_regeneration"] is not False or c["max_image_attempts_per_date"]!=1 or c["paid_fallback"] is not False or c["source_text_to_ai"] is not False:
        raise SmokeError("REVIEW_POLICY")
    return c
def load_candidate(query,date):
    from daily_backup import candidate_rows
    rows=candidate_rows(query,date)
    if len(rows)!=1:raise SmokeError("NO_UNIQUE_PRIVATE_DRAFT")
    d=json.loads(rows[0]["detail"])
    if d["publishable"] is not False or d["scope"]!="PRIVATE_REVIEW_ONLY" or d["date"]!=date or d["production_gates"]!="HOLD":raise SmokeError("DRAFT_SCOPE")
    ce.validate_writer(d["writer"])
    from phase14_generation import check_reader_copy
    check_reader_copy(d["writer"])
    return d,sha(canonical(d).encode())
def claim(query,key,stage,detail):
    return query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'STARTED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?) RETURNING run_id",[key,stage,canonical(detail),key,stage])==[{"run_id":key}]
def record(query,key,stage,outcome,detail):
    report={**detail,"publishable":False,"scope":"ENCRYPTED_PRIVATE_REVIEW"}
    if query("INSERT INTO execution_logs(run_id,stage,outcome,detail) VALUES(?,?,?,?) RETURNING run_id",[key,stage,outcome,canonical(report)])!=[{"run_id":key}]:raise SmokeError("AUDIT_WRITE")
    print("PHASE15 "+stage+" "+outcome,flush=True)
    return report
def parse_critic(result):
    v=model_json(result)
    if set(v)!={"decision","checks","issues"} or v["decision"] not in ("PASS","REJECT") or not isinstance(v["checks"],dict) or set(v["checks"])!=set(CHECKS) or any(type(x) is not bool for x in v["checks"].values()) or not isinstance(v["issues"],list) or len(v["issues"])>10 or any(not isinstance(x,str) or not x.strip() or len(x)>300 for x in v["issues"]):raise SmokeError("CRITIC_SCHEMA")
    return v,v["decision"]=="PASS" and all(v["checks"].values()) and not v["issues"]
def rights(query):
    status={}
    for sid in settings()["source_ids"]:
        rows=query("SELECT rights_status,social_media_allowed,evidence_id,source_version FROM source_registry WHERE source_id=?",[sid])
        status[sid]="APPROVED" if len(rows)==1 and rows[0]["rights_status"]=="APPROVED" and rows[0]["social_media_allowed"]==1 and rows[0]["evidence_id"] and rows[0]["source_version"] else "PENDING"
    return status
def exact_sources(d,seed):
    m=d["source_metadata"];a,hid=m["ayah_id"],m["hadith_provider_id"]
    s,v=map(int,a.split(":"));q=quran(s,v);h=hadith(hid)
    if metadata(q,h,a,hid,seed)!=m:raise SmokeError("SOURCE_CHANGED")
    return q,h
def summaries(d,seed):
    notes=settings()["visual_summaries"].get(d["topic_id"]) if seed and not d.get("source_pair_origin") else None
    notes=notes or {"quran":"Asal ayat ka matn aur tarjuma parhein.","hadith":"Asal hadith aur uska hawala parhein."}
    return {k:ce.roman(v,110,k) for k,v in notes.items()}
def critic_payload(d,seed,notes):
    w=ce.validate_writer(d["writer"])
    data={"topic_id":d["topic_id"],"candidate_brief":seed["brief"] if seed else None,"writer":w,"visual_summaries":notes}
    if seed and seed.get("scholar_guardrails"):data["scholar_guardrails"]=seed["scholar_guardrails"]
    if seed and seed.get("automated_evidence_guardrails"):data["automated_evidence_guardrails"]=seed["automated_evidence_guardrails"]
    if not canonical(data).isascii():raise SmokeError("PROSE_SCOPE")
    instruction="Respond ONLY with one raw JSON object; no markdown fences or extra text. Review only original Roman Urdu editorial prose against the supplied candidate brief; it is not independently approved. Do not authenticate sources or invent religious rulings. Reject unsupported specifics, bad language, invented quotations or misleading summaries. General practical advice must be grounded in the brief, not asserted as an obligation unless supported. If a brief is missing, reject religious claims that cannot be assessed. Output exactly one JSON object with decision PASS or REJECT, checks object with six exact boolean keys, and issues array of short strings. PASS only when all six are true and issues empty. Keys: "+",".join(CHECKS)
    if seed and seed.get("scholar_guardrails"):instruction+=" Reject any conflict with scholar guardrails or reviewed brief."
    if seed and seed.get("automated_evidence_guardrails"):instruction+=" Reject all interpretation or religious claims beyond the neutral brief and automated evidence guardrails."
    return {"messages":[{"role":"system","content":instruction},{"role":"user","content":canonical(data)}],"max_tokens":500,"stream":False}
def review_critic(query,key,d,digest,seed,notes,budget):
    prior=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=? ORDER BY log_id DESC LIMIT 1",[key,CRITIC])
    if prior:
        row=prior[0];detail=json.loads(row["detail"])
        if row["outcome"]=="PROSE_PASS" and detail.get("draft_sha256")==digest:
            return detail
        raise SmokeError("CRITIC_ALREADY_ATTEMPTED_OR_REJECTED")
    if not claim(query,key,CRITIC,{"draft_sha256":digest}):raise SmokeError("CRITIC_LOCK")
    try:
        payload=critic_payload(d,seed,notes)
        v,passed=parse_critic(budget("backup_critic" if d.get("replaces_sha256") else "critic",MODELS["critic"],payload))
        result=record(query,key,CRITIC,"PROSE_PASS" if passed else "REJECT",{"draft_sha256":digest,"critic_model":MODELS["critic"],"prompt_sha256":sha(canonical(payload).encode()),"critic_result":v,"full_source_ai_review":False,"religious_review":"PENDING"})
    except Exception as e:
        record(query,key,CRITIC,"HOLD",{"draft_sha256":digest,"reason":safe(e)})
        raise
    if not passed:raise SmokeError("CRITIC_REJECTED_NO_REGENERATION")
    return result
def safe(error):
    msg=str(error)
    if isinstance(error, ce.EditorialError):
        # EditorialError messages carry only field/schema names (never draft
        # prose), e.g. "Invalid model JSON" or "...field: title". Surfacing
        # them distinguishes critic-output vs writer-validation failures.
        return msg[:160] if msg and all(32<=ord(c)<127 for c in msg) else "EditorialError"
    if isinstance(error, background.VisualError):
        # These renderer messages contain layout fields and glyph IDs only.
        prefixes = ("Text overflow at minimum font size:", "Required font missing:",
                    "Font missing glyphs:", "Premium evidence overflow", "Invalid or oversized image result")
        return msg[:160] if msg.startswith(prefixes) else "VisualError"
    if isinstance(error,SmokeError):
        if msg in {"SOURCE_CHANGED","AI_ANALYTICS_INCOMPLETE","AI_FREE_PLAN_NOT_CONFIRMED","AI_USAGE_UNKNOWN","AI_ANALYTICS_PERMISSION_REQUIRED","AI_ANALYTICS_SCHEMA_REJECTED","CRITIC_SCHEMA","CRITIC_ALREADY_ATTEMPTED_OR_REJECTED","REVIEW_PASSWORD_MISSING","CRITIC_REJECTED_NO_REGENERATION","IMAGE_ATTEMPT_ALREADY_ADMITTED","RENDER_LOCK","PROSE_SCOPE","NO_DISTINCT_BACKUP","NO_RENDERABLE_DISTINCT_BACKUP","BACKUP_POOL_CHANGED","HISTORY_UNCERTAIN","HISTORY_MODEL","RENDER_REQUIRES_ATTENTION","RENDER_RECOVERY_ALREADY_ATTEMPTED","SEED_MISMATCH","LEGACY_SEED_MISMATCH","IMAGE_SIZE","IMAGE_FORMAT","VISUAL_TEXT_INTEGRITY"}:
            return msg
        if msg.startswith(("Cloudflare HTTP ","Network or JSON response failure","Cloudflare API did not confirm","Unknown or insufficient budget","Budget admission denied")):
            return msg[:120]
    return type(error).__name__
def hadith_slide_title(d):
    meta=d["source_metadata"]
    hid="HadeethEnc "+meta["hadith_provider_id"]
    if str(d.get("date",""))<"2026-12-10":
        return hid
    canon=str(meta.get("canonical_candidate") or "").strip()
    caption=d.get("caption_preview")
    ref=None
    if isinstance(caption,str) and caption.strip():
        last=caption.strip().splitlines()[-1]
        if " | " in last:
            ref=last.split(" | ",1)[1].strip()
    if ref is None and canon:
        import re
        m=re.fullmatch(r"(?:sahih-)?(bukhari|muslim):([1-9][0-9]{0,5})",canon)
        if m:
            col,num=m.groups()
            ref=("Sahih Al-Bukhari " if col=="bukhari" else "Sahih Muslim ")+num
    if not ref:
        return hid
    if canon:
        from caption_format import verified_collection_reference
        ref=verified_collection_reference(canon,ref)
    return hid if ref==hid else f"{ref} | {hid}"
def encode_slide(im):
    # Re-encode the original pixels, never resize, rewrite or crop evidence.
    for quality in (90,86,82,78):
        out=io.BytesIO()
        im.save(out,format="JPEG",quality=quality,optimize=True)
        raw=out.getvalue()
        if len(raw)<=512000:
            return raw
    raise SmokeError("IMAGE_SIZE")

def render_once(q,h,d,notes,bg,folder):
    w=ce.validate_writer(d["writer"])
    meta=d["source_metadata"]
    # No source text from the model. The complete provider reference remains on the evidence slide.
    ordinary={1:{"position":1,"title":w["title"],"introduction":w["introduction"]},4:{"position":4,"text":w["understanding"]},5:{"position":5,"actions":w["actions"],"cta":w["cta"]}}
    images=[]
    for n in range(1,6):
        if n==2:im,blocks=premium.evidence(bg,n,q,"Quran "+meta["ayah_id"],notes["quran"])
        elif n==3:im,blocks=premium.evidence(bg,n,h,hadith_slide_title(d),notes["hadith"])
        else:im,blocks=premium.ordinary(bg,ordinary[n],notes)
        for b in blocks:
            if renderer.sha(b["text"].encode())!=b["sha256"] or b["source_sha256"] is not None and b["source_sha256"]!=b["sha256"]:raise SmokeError("VISUAL_TEXT_INTEGRITY")
        raw=encode_slide(im)
        with Image.open(io.BytesIO(raw)) as check:
            if check.size!=(1080,1350) or check.format!="JPEG":raise SmokeError("IMAGE_FORMAT")
            check.load()
        (folder/f"slide-{n}.jpg").write_bytes(raw)
        fields=[b["field"] for b in blocks if b["source_sha256"] is not None]
        if n==2 and not {"arabic","urdu"}.issubset(fields):raise SmokeError("QURAN_FIELDS")
        if n==3 and not {"urdu","reference","grade"}.issubset(fields):raise SmokeError("HADITH_FIELDS")
        images.append({"position":n,"sha256":sha(raw),"dimensions":[1080,1350],"bytes":len(raw),"evidence_fields":fields})
    notice = q["source_notice"] + "\n\n" + h["source_notice"] + "\n\n" + tanzil_notice().decode()
    credits = q["attribution"] + "\nHadeethEnc.com " + h["version"] + "\n\n" + notice
    raw = render_notice_slide(credits)
    (folder/"slide-6.jpg").write_bytes(raw)
    images.append({"position":6,"sha256":sha(raw),"dimensions":[1080,1350],"bytes":len(raw),
                   "evidence_fields":["source_notices"],"notice_sha256":sha(notice.encode())})
    return images
def is_overflow_error(error,layout_overflow):
    return isinstance(error,background.VisualError) and (safe(error)=="VisualError" or layout_overflow(safe(error)))
def admitted_image_count(query,date):
    admitted=query("SELECT COUNT(*) AS n FROM execution_logs WHERE stage='PHASE9_AI_ADMISSION' AND json_extract(detail,'$.post_date')=? AND json_extract(detail,'$.role')='image'",[date])
    return admitted[0]["n"] if len(admitted)==1 else -1
def save_local_gradient(bgpath):
    bgpath.mkdir(exist_ok=True)
    gradient=Image.linear_gradient("L").resize((1080,1350))
    from PIL import ImageOps
    ImageOps.colorize(gradient,"#12382d","#887447").save(bgpath/"background.jpg")
def is_recoverable_render_hold(query,date,digest,failure,layout_overflow):
    if failure.get("draft_sha256")!=digest:
        return False
    reason=failure.get("reason")
    if reason in ("VisualError","IMAGE_SIZE") or layout_overflow(reason):
        return True
    # Recover prior single-shot Flux/budget/network hold when at most 1 image
    # admission ran, reusing the deterministic zero-AI local gradient.
    transient_bg=isinstance(reason,str) and (
        reason=="SmokeError"
        or reason.startswith(("Cloudflare HTTP ","Network or JSON","Cloudflare API","Invalid or oversized image","Unknown or insufficient budget","Budget admission denied"))
    )
    return transient_bg and admitted_image_count(query,date) in (0,1)
def load_source_bundle(query,date,budget):
    from daily_backup import review_key
    from phase27_approved import seed_for_draft
    d,digest=load_candidate(query,date)
    key=review_key(date,d)
    seed=seed_for_draft(query,generation_settings()["candidate_seeds"],d)
    if seed and (seed["ayah_id"]!=d["source_metadata"]["ayah_id"] or seed["hadith_provider_id"]!=d["source_metadata"]["hadith_provider_id"]):
        raise SmokeError("SEED_MISMATCH")
    q,h=exact_sources(d,seed);notes=summaries(d,seed)
    return d,digest,key,seed,q,h,notes,build(query,date)
def render_and_encrypt(query,key,date,d,digest,critic,q,h,notes,budget,password,layout_overflow):
    # The exact existing draft is used. No rewrite/regeneration on rejection.
    previous=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=? ORDER BY log_id DESC LIMIT 1",[key,RENDER])
    recovery=False
    if previous:
        last=previous[0]
        if last["outcome"]=="ENCRYPTED_REVIEW_READY":
            print("PHASE15 SKIP_COMPLETED_RENDER")
            return
        failure=json.loads(last["detail"])
        if last["outcome"]!="HOLD" or not is_recoverable_render_hold(query,date,digest,failure,layout_overflow):
            print(f"::warning::PHASE15 RENDER_ATTENTION outcome={last['outcome']} reason={failure.get('reason')}",flush=True)
            raise SmokeError("RENDER_REQUIRES_ATTENTION")
        recovery=True
    if recovery:
        if not claim(query,key,"PHASE15_LOCAL_LAYOUT_V3",{"draft_sha256":digest}):
            raise SmokeError("RENDER_RECOVERY_ALREADY_ATTEMPTED")
        admitted_n=1
    else:
        admitted_n=admitted_image_count(query,date)
        if admitted_n not in ((0,1) if d.get("replaces_sha256") else (0,)):raise SmokeError("IMAGE_ATTEMPT_ALREADY_ADMITTED")
        if not claim(query,key,RENDER,{"draft_sha256":digest}):raise SmokeError("RENDER_LOCK")
    try:
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/"private";folder.mkdir(mode=0o700)
            bgpath=Path(tmp)/"background"
            local_background=recovery or admitted_n==1
            if local_background:
                # Reuse local gradient background when layout recovery or prior image admission ran.
                save_local_gradient(bgpath)
            else:
                try:
                    background.generate(bgpath,attempt=0,topic_id=d["topic_id"],budget=budget)
                except (SmokeError,background.VisualError) as bg_e:
                    msg=str(bg_e)
                    recoverable_bg=(
                        (isinstance(bg_e,background.VisualError) and msg=="Invalid or oversized image result")
                        or (isinstance(bg_e,SmokeError) and (msg.startswith(("Cloudflare HTTP ","Unknown or insufficient budget","Budget admission denied")) or msg in ("Network or JSON response failure; no retry","Cloudflare API did not confirm success","AI_USAGE_UNKNOWN","AI_ANALYTICS_INCOMPLETE","AI_ANALYTICS_SCHEMA_REJECTED")))
                    )
                    if not recoverable_bg:
                        raise
                    local_background=True
                    print(f"::warning::PHASE15 BACKGROUND_LOCAL_FALLBACK {safe(bg_e)}",flush=True)
                    save_local_gradient(bgpath)
            with Image.open(bgpath/"background.jpg") as im:
                images=render_once(q,h,d,notes,im.convert("RGB"),folder)
            # Full exact notices remain in the encrypted package; placement not yet approved.
            (folder/"caption-preview.txt").write_text(d["caption_preview"],encoding="utf-8")
            (folder/"source-notices.txt").write_bytes(q["source_notice"].encode()+b"\n\n"+h["source_notice"].encode()+b"\n\n"+tanzil_notice())
            report={"artifact_run_id":int(os.environ["GITHUB_RUN_ID"]),"date":date,"topic_id":d["topic_id"],"draft_sha256":digest,"critic_sha256":sha(canonical(critic).encode()),"source_metadata":d["source_metadata"],"slides":images,"caption_sha256":sha(d["caption_preview"].encode()),"notice_sha256":sha((folder/"source-notices.txt").read_bytes()),"background_sha256":sha((bgpath/"background.jpg").read_bytes()),"rights":rights(query),"source_notice_placement":"IN_CAROUSEL","alias_status":d["alias_status"],"relationship_status":"PENDING","visual_review":"PENDING","semantic_status":"HOLD_UNCALIBRATED","production_receipt":"PENDING","ai_label_required":True,"automatic_regeneration":False,"publishable":False}
            if local_background:
                report["background_mode"]="LOCAL_GRADIENT_V1"
            (folder/"review.json").write_text(canonical(report),encoding="utf-8")
            dest=ROOT/"phase15-review-encrypted.7z"
            encrypt(folder,dest,password)
            report["archive_sha256"]=sha(dest.read_bytes())
            record(query,key,RENDER,"ENCRYPTED_REVIEW_READY",report)
    except Exception as e:
        record(query,key,RENDER,"HOLD",{"draft_sha256":digest,"reason":safe(e)})
        raise
def main():
    settings();config()
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    from phase9_daily import preparation_date
    now=dt.datetime.now(dt.timezone.utc)
    date=preparation_date(query,now,target_date(now))
    if query("SELECT post_id FROM posts WHERE publish_date=? OR state IN ('PUBLISHING','PUBLISH_UNCERTAIN') LIMIT 1",[date]):
        print("PHASE15 SKIP_EXISTING_OR_UNCERTAIN");return
    try:d,digest=load_candidate(query,date)
    except SmokeError:
        print("PHASE15 HOLD_NO_UNIQUE_PRIVATE_DRAFT");return
    from daily_backup import layout_overflow,prepare,review_key
    budget=build(query,date)
    initial_key=review_key(date,d)
    prev_render=query("SELECT outcome,detail FROM execution_logs WHERE run_id=? AND stage=? ORDER BY log_id DESC LIMIT 1",[initial_key,RENDER])
    prev_local=query("SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE15_LOCAL_LAYOUT_V3' LIMIT 1",[initial_key])
    local_recoverable=False
    if prev_render and not prev_local and prev_render[0]["outcome"]=="HOLD":
        try:
            fail_detail=json.loads(prev_render[0]["detail"])
            local_recoverable=is_recoverable_render_hold(query,date,digest,fail_detail,layout_overflow)
        except Exception:
            local_recoverable=False
    if not local_recoverable:
        try:prepare(query,date,d,digest,budget)
        except Exception as e:
            # Backup exhaustion (no distinct/renderable alternate today) is a
            # business HOLD for this date, not a crash. Tomorrow's fresh draft
            # is unaffected; the failed evidence is never bypassed.
            print("PHASE15 BACKUP_HOLD "+safe(e));return
    d,digest,key,seed,q,h,notes,budget=load_source_bundle(query,date,budget)
    try:critic=review_critic(query,key,d,digest,seed,notes,budget)
    except (ce.EditorialError,SmokeError) as e:
        recoverable=(not d.get("replaces_sha256") and (isinstance(e,ce.EditorialError) or str(e) in ("CRITIC_SCHEMA","CRITIC_REJECTED_NO_REGENERATION","PROSE_SCOPE")))
        if not recoverable:
            print("PHASE15 CRITIC_HOLD "+safe(e));return
        try:
            prepare(query,date,d,digest,budget)
            d,digest,key,seed,q,h,notes,budget=load_source_bundle(query,date,budget)
            critic=review_critic(query,key,d,digest,seed,notes,budget)
        except Exception as alt_e:
            print("PHASE15 CRITIC_HOLD "+safe(alt_e));return
    except Exception as e:
        print("PHASE15 CRITIC_HOLD "+safe(e));return
    password=validate_password(os.environ.get("DEENFLOW_REVIEW_PASSWORD",""))
    try:
        render_and_encrypt(query,key,date,d,digest,critic,q,h,notes,budget,password,layout_overflow)
        return
    except Exception as e:
        if not is_overflow_error(e,layout_overflow) and not (isinstance(e,SmokeError) and str(e)=="IMAGE_SIZE"):
            raise
    # First-pass overflow self-heals inside the same run: try local layout recovery once
    # if not yet attempted, then fall back to an independently verified alternate draft.
    if not query("SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE15_LOCAL_LAYOUT_V3' LIMIT 1",[key]):
        try:
            render_and_encrypt(query,key,date,d,digest,critic,q,h,notes,budget,password,layout_overflow)
            return
        except Exception as local_e:
            if not is_overflow_error(local_e,layout_overflow):
                raise
    if d.get("replaces_sha256"):
        print("::warning::PHASE15 RENDER_HOLD BACKUP_OVERFLOW")
        return
    try:
        prepare(query,date,d,digest,budget)
    except Exception as backup_e:
        print("PHASE15 BACKUP_HOLD "+safe(backup_e))
        return
    d,digest,key,seed,q,h,notes,budget=load_source_bundle(query,date,budget)
    try:critic=review_critic(query,key,d,digest,seed,notes,budget)
    except Exception as alt_e:
        print("PHASE15 CRITIC_HOLD "+safe(alt_e));return
    try:
        render_and_encrypt(query,key,date,d,digest,critic,q,h,notes,budget,password,layout_overflow)
    except Exception as alt_render_e:
        if is_overflow_error(alt_render_e,layout_overflow):
            print("::warning::PHASE15 RENDER_HOLD "+safe(alt_render_e));return
        raise
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("PHASE15 HOLD "+safe(e))
