"""One-time Dec 7 layout revision; no Meta writes or new content approvals."""
import argparse
import json
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from phase20_reserve import ROOT, BASE, assets, need, one, audit
from phase9_daily import canonical, sha, get
from phase15_review import exact_sources, load_candidate
from phase14_generation import settings
from phase27_approved import seed_for_draft
from phase10_release_preflight import tanzil_notice
from phase6_seed_d1 import find_db, remote
from phase3_cloudflare import secret

POST = "SUPERVISED-2026-12-07-IMAN-04"
DATE = "2026-12-07"
OLD = "67befd2375db6df62c77477fdfd2770e5829f640c5a619da96f1390becbdd4b6"
STAGE = "DEC7_OWNER_FIVE_SLIDE_LAYOUT"
DIR = ROOT / "site" / "media" / DATE
MANIFEST = ROOT / "site" / "manifest" / (DATE + ".json")
EXPECTED_NOTICES = "cecef9876d87d26dcf099f8d0dfe4bf4ea00cbe499e394226a443157a9983705"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
CONDENSED = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed.ttf"

def notices(q,h):
    t = tanzil_notice().decode()
    return q["source_notice"] + "\n\n" + h["source_notice"] + "\n\n" + t

def render(source, output, w, q, h):
    with Image.open(source) as img:
        need(img.size == (1080,1350), "OLD_ASSET_SIZE")
        im = img.convert("RGB")
    d = ImageDraw.Draw(im)
    ivory, dark, ink, gold = "#fff9eb", "#0a3026", "#193b32", "#d9b76c"
    d.rounded_rectangle((45,160,1035,1190), radius=27, fill=ivory, outline=gold, width=3)
    def label(x,y,s,size,bold=False,fill=ink,bound=1015):
        f = ImageFont.truetype(BOLD if bold else FONT, size)
        need(x + d.textlength(s,font=f) <= bound, "ACTION_WIDTH")
        d.text((x,y),s,font=f,fill=fill)
    label(70,174,"Rozmarrah amal",39,True)
    need(len(w["actions"])==3, "ACTION_COUNT")
    for n,s in enumerate(w["actions"],1):
        y=231+40*(n-1)
        d.rounded_rectangle((71,y,101,y+30),radius=6,fill=dark)
        label(80,y+1,str(n),19,True,ivory)
        label(115,y,s,26)
    label(71,358,w["cta"],23,True)
    d.line((70,409,1010,409),fill=gold,width=3)
    label(70,423,"Asal zaraye aur huqooq",31,True)
    d.line((467,455,467,1174),fill=gold,width=2)
    def typeset(text,x,w):
        for size in range(23,17,-1):
            f=ImageFont.truetype(CONDENSED,size)
            lines=[]
            for raw in text.splitlines():
                line=""
                for word in re.findall(r"\s+|\S+",raw):
                    if line and d.textlength(line+word,font=f)>w:
                        lines.append(line);line=""
                    while d.textlength(word,font=f)>w:
                        n=next(i for i in range(2,len(word)+1) if d.textlength(word[:i],font=f)>w)-1
                        lines.append(word[:n]);word=word[n:]
                    line+=word
                lines.append(line)
            height=lambda l: size+2 if l.strip() else 6
            if 466+sum(map(height,lines))<=1175:
                y=466
                for l in lines:
                    if l.strip():
                        d.text((x,y),l,font=f,fill=ink)
                    y+=height(l)
                return
        raise ValueError("SOURCE_NOTICE_OVERFLOW")
    typeset(q["attribution"]+"\n\n"+q["source_notice"]+"\n\nHadeethEnc.com "+h["version"]+"\n\n"+h["source_notice"],71,377)
    typeset(tanzil_notice().decode(),482,532)
    im.save(output,format="JPEG",quality=94,optimize=True,subsampling=0)
    need(0 < output.stat().st_size <= 512000,"IMAGE_BYTES")

def revised_shape(m, old, report):
    need({k:v for k,v in m.items() if k!="slides"}=={k:v for k,v in old.items() if k!="slides"} and m["post_id"]==POST and m["post_date"]==DATE, "LAYOUT_ONLY")
    need(len(old["slides"])==6 and len(m["slides"])==5 and m["slides"][:4]==old["slides"][:4], "FIRST_FOUR")
    need(m["slides"][-1]=={**old["slides"][4],"sha256":report["fifth_sha256"]} and m["slides"][-1]["sha256"]!=old["slides"][4]["sha256"], "FIFTH_SLIDE")
    need(report["notice_sha256"]==EXPECTED_NOTICES and report["caption_sha256"]==m["caption_sha256"]==sha(m["caption"].encode()), "LAYOUT_NOTICES_CAPTION")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["stage","reserve"])
    args=parser.parse_args()
    tmp=Path(__import__("os").environ["RUNNER_TEMP"])
    token=secret("CLOUDFLARE_D1_API_TOKEN");db=find_db(token)
    query=lambda sql,params=None:remote(db,token,sql,params)
    p=one(query,"SELECT p.state,p.manifest_sha256,p.instagram_media_id,p.published_at FROM posts p JOIN reservations r ON r.post_id=p.post_id AND r.publish_date=p.publish_date WHERE p.post_id=? AND p.publish_date=?",[POST,DATE])
    need(p=={"state":"DRAFT","manifest_sha256":OLD,"instagram_media_id":None,"published_at":None},"OLD_RESERVATION_NOT_HELD")
    old_approval=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage='DAILY_SUPERVISED_RESERVATION' AND outcome='READY'",[POST])
    need(old_approval["manifest_sha256"]==OLD,"BASE_APPROVAL")
    d,digest=load_candidate(query,DATE)
    need(digest==old_approval["draft_sha256"],"DRAFT_HASH")
    seed=seed_for_draft(query,settings()["candidate_seeds"],d)
    q,h=exact_sources(d,seed)
    notice_hash=sha(notices(q,h).encode())
    need(notice_hash==EXPECTED_NOTICES,"SOURCE_NOTICES_CHANGED")
    if args.mode=="stage":
        raw=MANIFEST.read_bytes()
        need(sha(raw)==OLD,"OLD_MANIFEST_HASH")
        old=json.loads(raw)
        for item in old["slides"]:
            original=DIR/f"slide-{item['position']}.jpg"
            need(sha(original.read_bytes())==item["sha256"],"OLD_ASSET_HASH")
        revised=tmp/"revised-slide5.jpg"
        render(DIR/"slide-5.jpg",revised,d["writer"],q,h)
        fifth_sha=sha(revised.read_bytes())
        m={**old,"slides":[*old["slides"][:4],{**old["slides"][4],"sha256":fifth_sha}]}
        report={"old_manifest_sha256":OLD,"new_manifest_sha256":sha(canonical(m).encode()),"caption_sha256":m["caption_sha256"],"fifth_sha256":fifth_sha,"notice_sha256":notice_hash,"owner_layout_decision":"FIVE_SLIDES_ACCEPT_DELAY"}
        revised_shape(m,old,report)
        (tmp/"dec7-old-manifest.json").write_bytes(raw)
        (tmp/"dec7-layout-report.json").write_text(canonical(report))
        (DIR/"slide-5.jpg").write_bytes(revised.read_bytes())
        MANIFEST.write_text(canonical(m))
        print("DEC7 FIVE_SLIDE_STAGED")
        return
    old=json.loads((tmp/"dec7-old-manifest.json").read_bytes())
    report=json.loads((tmp/"dec7-layout-report.json").read_bytes())
    raw,mime=get(BASE+"manifest/"+DATE+".json",65536)
    need(mime=="application/json" and raw==MANIFEST.read_bytes() and sha(raw)==report["new_manifest_sha256"],"FRESH_PUBLIC_MANIFEST")
    m=json.loads(raw)
    revised_shape(m,old,report);assets(m)
    # Validate through the normal Phase 21 gates against the candidate before
    # allowing production state to move. No actual D1 write in this dry check.
    from phase21_pilot import verify
    candidate={"post_id":POST,"publish_date":DATE,"state":"READY","manifest_sha256":report["new_manifest_sha256"]}
    result,_=verify(query,DATE,staged=(candidate,report))
    need(result and result["manifest_sha256"]==report["new_manifest_sha256"],"RECHECK")
    detail=canonical(report)
    query("INSERT INTO execution_logs(run_id,stage,outcome,detail) SELECT ?,?,'VERIFIED',? WHERE EXISTS (SELECT 1 FROM posts WHERE post_id=? AND publish_date=? AND state='DRAFT' AND manifest_sha256=? AND instagram_media_id IS NULL AND published_at IS NULL) AND NOT EXISTS (SELECT 1 FROM execution_logs WHERE run_id=? AND stage=?)", [POST,STAGE,detail,POST,DATE,OLD,POST,STAGE])
    verified=audit(query,"SELECT detail FROM execution_logs WHERE run_id=? AND stage=? AND outcome='VERIFIED'",[POST,STAGE])
    need(verified==report,"LAYOUT_AUDIT_READBACK")
    rows=query("UPDATE posts SET state='READY',manifest_sha256=? WHERE post_id=? AND publish_date=? AND state='DRAFT' AND manifest_sha256=? AND instagram_media_id IS NULL AND published_at IS NULL AND EXISTS (SELECT 1 FROM reservations WHERE post_id=posts.post_id AND publish_date=posts.publish_date) RETURNING state,manifest_sha256",[report["new_manifest_sha256"],POST,DATE,OLD])
    need(rows==[{"state":"READY","manifest_sha256":report["new_manifest_sha256"]}],"REVISED_READY_READBACK")
    print("DEC7 FIVE_SLIDE_READY")

if __name__=="__main__":
    main()
