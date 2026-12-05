"""Exact authorized hosting and final authorization audit. No automatic publication.
The public review manifest is NOT the production READY manifest.
"""
import html,io,json,os,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
for folder in ("research","editorial","topics","visual"):sys.path.insert(0,str(ROOT/folder))
from phase9_daily import canonical,sha,get,SmokeError
from phase17_compliance import full_caption,verify_package
from phase15_review import load_candidate,exact_sources
from phase14_generation import settings as generation_settings
from phase10_release_preflight import tanzil_notice
from phase9_review_bundle import validate_password
from phase9_archive import immutable_write
from phase6_seed_d1 import find_db,remote
from phase3_cloudflare import secret
from PIL import Image
BASE="https://arkhan752.github.io/deenflow-ai/"
CFG=json.loads((ROOT/"config/phase19_hosting.json").read_text())
DATE=CFG["date"];KEY="PHASE19-"+DATE
IDS=["tanzil-uthmani-1.1","quranenc-urdu-junagarhi-1.1.3","hadeethenc-urdu-v1.36.0"]
def need(v,code):
    if not v:raise SmokeError(code)
def one(query,sql,params):
    rows=query(sql,params);need(len(rows)==1,"EVIDENCE_NOT_UNIQUE");return rows[0]
def audit(query,sql,params):
    return json.loads(one(query,sql,params)["detail"])
def context(query):
    need(CFG["scope"]=="EXACT_OWNER_AUTHORIZED_HOSTING_ONLY" and CFG["owner_hosting_requested"] is True and CFG["owner_release_requested"] is True and CFG["production_authorized"] is False and CFG["regeneration"] is False,"HOST_SCOPE")
    d,digest=load_candidate(query,DATE)
    need(digest==CFG["draft_sha256"],"DRAFT_HASH")
    comp=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE17_PUBLIC_TERMS_PREFLIGHT' AND outcome='COMPLIANCE_READY_PRIVATE'",["PHASE17-"+DATE])
    owner=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE16_OWNER_REVIEW' AND outcome='OWNER_ATTESTED'",["PHASE15-"+DATE])
    render=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE15_RENDER' AND outcome='ENCRYPTED_REVIEW_READY'",["PHASE15-"+DATE])
    critic=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE15_CRITIC' AND outcome='PROSE_PASS'",["PHASE15-"+DATE])
    semantic=audit(query,"SELECT detail FROM execution_logs WHERE stage='PHASE18_DAILY_SEMANTIC' AND outcome='SCREEN_PASS' AND json_extract(detail,'$.date')=?",[DATE])
    need(all(x["draft_sha256"]==digest for x in (comp,owner,render,critic,semantic)),"EVIDENCE_HASH")
    need(comp["compliance_archive_sha256"]==CFG["archive_sha256"] and comp["caption_sha256"]==CFG["caption_sha256"] and comp["source_notices"]=="PASS_FULL_IN_CAPTION" and comp["general_source_rights"]=="PASS_CONDITIONAL_SCOPE","COMPLIANCE")
    need(owner["archive_sha256"]==render["archive_sha256"]==comp["archive_sha256"] and owner["slides"]==[{"position":s["position"],"sha256":s["sha256"]} for s in comp["slides"]] and comp["slides"]==render["slides"],"OWNER_ASSET_HASH")
    need(critic["critic_result"]["decision"]=="PASS" and all(critic["critic_result"]["checks"].values()) and not critic["critic_result"]["issues"] and semantic["decision"]=="PASS","EDITORIAL_OR_SEMANTIC")
    need(not query("SELECT post_id FROM posts WHERE publish_date=? OR state IN ('PUBLISHING','PUBLISH_UNCERTAIN')",[DATE]),"POST_EXISTS_OR_UNCERTAIN")
    for sid,version in zip(IDS,("1.1","1.1.3","v1.36.0")):
        row=one(query,"SELECT rights_status,social_media_allowed,commercial_allowed,roman_script_allowed,source_version,evidence_id FROM source_registry WHERE source_id=?",[sid])
        need(row["rights_status"]=="APPROVED" and row["social_media_allowed"]==1 and row["commercial_allowed"]==0 and row["roman_script_allowed"]==0 and row["source_version"]==version and (sid==IDS[0] or row["evidence_id"]=="PUBLIC_TERMS_VERBATIM_2026-12-05"),"CURRENT_RIGHTS")
    alias=one(query,"SELECT canonical_id,collection_reference,evidence_id,status FROM hadith_alias_registry WHERE source_id=? AND source_record_id='3331'",[IDS[2]])
    need(alias=={"canonical_id":"bukhari:2766","collection_reference":"Sahih al-Bukhari 2766","evidence_id":CFG["alias_evidence_id"],"status":"VERIFIED"},"ALIAS")
    need(not query("SELECT ayah_id FROM used_ayahs WHERE ayah_id='4:10'") and not query("SELECT canonical_id FROM used_hadiths WHERE canonical_id IN ('bukhari:2766','sahih-bukhari:2766') OR source_record_id='3331'"),"REFERENCE_REUSED")
    q,h=exact_sources(d,generation_settings()["candidate_seeds"][d["topic_id"]])
    need((not q["footnotes"] or "footnotes" in comp["slides"][1]["evidence_fields"]) and {"arabic","urdu"}.issubset(comp["slides"][1]["evidence_fields"]),"QURAN_FIELDS")
    need({"urdu","reference","grade"}.issubset(comp["slides"][2]["evidence_fields"]),"HADITH_FIELDS")
    caption,style=full_caption(d,q,h,tanzil_notice().decode("utf-8"))
    need(sha(caption.encode())==comp["caption_sha256"] and len(caption)==comp["caption_chars"] and len(caption)<=2200,"FINAL_CAPTION")
    return d,comp,owner,render,semantic,q,h,caption
def manifest(d,comp,caption):
    return {"kind":"VERIFIED_SOURCE_REVIEW","status":"HOSTED_REVIEW","verification_status":"RELEASE_HOLD","publishable":False,"release_scope":"OWNER_AUTHORIZED_HOSTING_ONLY","post_date":DATE,"draft_sha256":comp["draft_sha256"],"caption_sha256":comp["caption_sha256"],"source_ids":IDS,"caption":caption,"slides":[{"position":s["position"],"url":BASE+"media/"+DATE+"/slide-"+str(s["position"])+".jpg","sha256":s["sha256"],"dimensions":s["dimensions"]} for s in comp["slides"]]}
def page(m):
    title="DeenFlow AI - Yateem ka haq, hamari zimmedari"
    imgs="".join('<figure><img loading="lazy" src="'+html.escape(s["url"],quote=True)+'" alt="Slide '+str(s["position"])+'"></figure>' for s in m["slides"])
    return ('<!doctype html><html lang="ur-Latn"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>'+title+'</title><style>body{margin:24px auto;max-width:760px;padding:0 16px;background:#122a26;color:#f4efe2;font:16px system-ui}img{width:100%;height:auto}figure{margin:16px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;background:#203c35;padding:16px}a{color:#e8c674}</style></head><body><h1>'+title+'</h1><p>Review copy — Instagram publication is not authorized by this page.</p>'+imgs+'<h2>Caption aur asal zaraye</h2><pre>'+html.escape(m["caption"])+'</pre><p><a href="https://tanzil.net">Tanzil</a> · <a href="https://quranenc.com/en/browse/urdu_junagarhi">QuranEnc</a> · <a href="https://hadeethenc.com/ur/browse/hadith/3331">HadeethEnc</a></p></body></html>').encode()
def stage(query):
    d,comp,owner,render,semantic,q,h,caption=context(query)
    archive=ROOT/"phase19-input"/"phase17-compliance-encrypted.7z"
    need(archive.is_file() and 0<archive.stat().st_size<4000000 and sha(archive.read_bytes())==CFG["archive_sha256"],"ARCHIVE_HASH")
    pw=validate_password(os.environ.get("DEENFLOW_REVIEW_PASSWORD",""))
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)
        rc=subprocess.run(["7z","x","-p"+pw,"-o"+tmp,"-y",str(archive)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60)
        need(rc.returncode==0,"DECRYPT")
        expected={"caption-preview.txt","source-notices.txt","review.json","caption-final.txt","release-preflight.json",*[f"slide-{i}.jpg" for i in range(1,6)]}
        need({x.name for x in p.iterdir()}==expected and all(x.is_file() and not x.is_symlink() for x in p.iterdir()),"ARCHIVE_FILE_SET")
        need((p/"caption-final.txt").read_bytes()==caption.encode(),"ARCHIVE_CAPTION")
        report=json.loads((p/"release-preflight.json").read_text())
        need(report=={k:v for k,v in comp.items() if k not in ("compliance_archive_sha256","general_source_rights")},"ARCHIVE_REPORT")
        (p/"caption-final.txt").unlink();(p/"release-preflight.json").unlink()
        verify_package(p,d,render,owner,q,h)
        m=manifest(d,comp,caption)
        for s in comp["slides"]:immutable_write(ROOT/"site/media"/DATE/f"slide-{s['position']}.jpg",(p/f"slide-{s['position']}.jpg").read_bytes())
        immutable_write(ROOT/"site/review"/DATE/"manifest.json",canonical(m).encode())
        immutable_write(ROOT/"site/review"/DATE/"index.html",page(m))
    print("PHASE19 EXACT_OWNER_AUTHORIZED_HOSTING_PREPARED",flush=True)
def verify_public(query):
    d,comp,owner,render,semantic,q,h,caption=context(query)
    m=manifest(d,comp,caption);raw=canonical(m).encode()
    b,k=get(BASE+"review/"+DATE+"/manifest.json",65536)
    need(b==raw and k=="application/json","PUBLIC_MANIFEST")
    b,k=get(BASE+"review/"+DATE+"/index.html",65536)
    need(b==page(m) and k=="text/html","PUBLIC_PAGE")
    for s in m["slides"]:
        b,k=get(s["url"],512000)
        need(k=="image/jpeg" and sha(b)==s["sha256"],"PUBLIC_IMAGE")
        with Image.open(io.BytesIO(b)) as im:need(im.format=="JPEG" and im.size==(1080,1350),"PUBLIC_DIMENSIONS");im.load()
    rel=CFG["relationship_evidence"]
    evidence={"draft_sha256":comp["draft_sha256"],"source_metadata":comp["source_metadata"],"relationship":rel}
    relationship_id="REL-2026-12-06-4-10-3331"
    digest=sha(canonical(evidence).encode())
    query("INSERT INTO editorial_relationships(relationship_id,topic_id,ayah_id,canonical_hadith_id,evidence_sha256,relationship_kind,reviewed_brief,evidence_links_json,status) VALUES(?,?,?,?,?,?,?,?, 'CANDIDATE') ON CONFLICT(relationship_id) DO NOTHING",[relationship_id,d["topic_id"],"4:10","bukhari:2766",digest,rel["kind"],rel["brief"],canonical(rel["links"])])
    row=one(query,"SELECT status,evidence_sha256 FROM editorial_relationships WHERE relationship_id=?",[relationship_id])
    need(row["evidence_sha256"]==digest and row["status"] in ("CANDIDATE","APPROVED"),"RELATIONSHIP_CONFLICT")
    result={"date":DATE,"draft_sha256":comp["draft_sha256"],"caption_sha256":comp["caption_sha256"],"public_manifest_sha256":sha(raw),"public_review_url":BASE+"review/"+DATE+"/","media":m["slides"],"owner_hosting_authorization":"PASS","owner_launch_request":"RECORDED","alias":"VERIFIED","factual_relationship":"SUPPORTED","relationship_registry_status":row["status"],"source_rights":"PASS_CONDITIONAL","source_integrity":"PASS","original_prose_critic":"PASS","candidate_semantic":"PASS","visual_owner_review":"ATTESTED","independent_qualified_review":"NOT_VERIFIED","final_exact_caption_review":"NOT_VERIFIED","global_autonomous_calibration":False,"public_https":"PASS","production_authorization":"HOLD","publishable":False}
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,'PHASE19_PUBLIC_HOSTING','HOSTED_VERIFIED',? WHERE NOT EXISTS(SELECT 1 FROM execution_logs WHERE run_id=? AND stage='PHASE19_PUBLIC_HOSTING')",[KEY,canonical(result),KEY])
    check=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='PHASE19_PUBLIC_HOSTING' AND outcome='HOSTED_VERIFIED'",[KEY])
    need(check==result,"HOST_AUDIT_READBACK")
    print("PHASE19 PUBLIC_HTTPS_PASS; production authorization remains HOLD",flush=True)
def main():
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    if sys.argv[1:]==["stage"]:stage(query)
    elif sys.argv[1:]==["verify"]:verify_public(query)
    else:raise SmokeError("MODE")
if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("PHASE19 HOLD "+(str(e) if isinstance(e,SmokeError) and str(e).isupper() and len(str(e))<80 else type(e).__name__))
