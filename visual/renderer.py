"""Five-slide private synthetic carousel renderer. All typography drawn by Pillow."""
import argparse,copy,hashlib,json,re,sys,unicodedata
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps,features,__version__ as pillow_version
from fontTools.ttLib import TTFont
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"editorial"))
import content_engine as ce
from background import VisualError,sha
W,H=1080,1350
M=72
INK="#18382d"; MUTED="#486458"; CREAM="#f7f1e2"; GOLD="#b3904c"; DARK="#12382d"
def settings():return json.loads((ROOT/"config/visual_config.json").read_text())
@lru_cache(maxsize=8)
def font_info(role):
    name=settings()["font_files"][role]
    candidates=sorted(Path("/usr/share/fonts").rglob(name))
    if not candidates:raise VisualError("Required font missing: "+name)
    p=candidates[0]
    with TTFont(p) as f:
        cmap=f.getBestCmap()
        version=f["name"].getDebugName(5) or "unknown"
    return p,set(cmap),{"file":name,"version":version,"sha256":sha(p.read_bytes())}
def check_text(text,role):
    if not isinstance(text,str) or not text.strip() or len(text)>16000:raise VisualError("Invalid text block")
    if re.search(r"[\u0900-\u097f]",text):raise VisualError("Devanagari prohibited")
    _,cmap,_=font_info(role)
    missing=sorted({ord(c) for c in text if c not in " \n\r\t" and ord(c) not in cmap})
    if missing:raise VisualError("Font missing glyphs: "+",".join("U+%04X"%x for x in missing[:12]))
    if any(unicodedata.category(c)=="Cc" and c not in "\n\r\t" for c in text):raise VisualError("Unsupported control")
    if "\r" in text or "\t" in text:raise VisualError("Unsupported line separators: hold rather than normalize")
def wrap(draw,text,font,direction,width):
    """Keep all code points as contiguous spans; newline is layout only."""
    spans=[];start=0;line=""
    for token in re.findall(r"\n|[^\S\n]+|[^\s]+",text):
        if token=="\n":
            spans.append((start,start+len(line)+1,line));start+=len(line)+1;line=""
            continue
        candidate=line+token
        bbox=draw.textbbox((0,0),candidate,font=font,direction=direction)
        if bbox[2]-bbox[0]>width:
            if not line:raise VisualError("Unbreakable text exceeds width")
            spans.append((start,start+len(line),line));start+=len(line);line=token
            bb=draw.textbbox((0,0),line,font=font,direction=direction)
            if bb[2]-bb[0]>width:raise VisualError("Unbreakable text exceeds width")
        else:line=candidate
    if line:spans.append((start,start+len(line),line))
    if "".join(text[a:b] for a,b,_ in spans)!=text:raise VisualError("Source wrap changed text")
    return spans
def block(draw,text,box,role,maximum,minimum,blocks,field,*,direction="ltr",fill=INK,align="left",source_id=None,expected_hash=None,gap_ratio=.23,min_gap=8):
    check_text(text,role)
    if expected_hash is not None and sha(text.encode())!=expected_hash:raise VisualError("Source checksum mismatch")
    x0,y0,x1,y1=box
    if not (M<=x0<x1<=W-M and M<=y0<y1<=H-M):raise VisualError("Unsafe text region")
    path,_,info=font_info(role)
    for size in range(maximum,minimum-1,-2):
        font=ImageFont.truetype(str(path),size,layout_engine=ImageFont.Layout.RAQM)
        try:spans=wrap(draw,text,font,direction,x1-x0)
        except VisualError:continue
        metrics=[draw.textbbox((0,0),line,font=font,direction=direction) if line.strip() else (0,0,0,0) for _,_,line in spans]
        gap=max(min_gap,round(size*gap_ratio));heights=[max(round(size*.84),b[3]-b[1]) for b in metrics]
        if sum(heights)+gap*max(0,len(heights)-1)>y1-y0:continue
        y=y0;lines=[]
        for (a,b,line),bb,height in zip(spans,metrics,heights):
            width=bb[2]-bb[0];x=x1-width if align=="right" else x0+(x1-x0-width)//2 if align=="center" else x0
            ink=[x,y,x+width,y+bb[3]-bb[1]]
            if ink[0]<x0 or ink[2]>x1 or ink[3]>y1:raise VisualError("Text overflow")
            if line.strip():draw.text((x-bb[0],y-bb[1]),line,font=font,direction=direction,fill=fill)
            lines.append({"start":a,"end":b,"ink_box":ink})
            y+=height+gap
        blocks.append({"field":field,"text":text,"sha256":sha(text.encode()),"source_id":source_id,"source_sha256":expected_hash,"direction":direction,"font":info,"font_size":size,"region":list(box),"lines":lines})
        return
    raise VisualError("Text overflow at minimum font size: "+field)
def fixture():
    e=ce.fixture()
    # Actual nonreligious Arabic and Urdu strings, not invented scripture.
    q=e["quran"];h=e["hadith"]
    q["arabic"]="الْوَقْتُ مُهِمٌّ، وَالْوُصُولُ فِي الْمَوْعِدِ عَادَةٌ جَيِّدَةٌ."
    q["urdu"]="وقت کی پابندی ایک اچھی عادت ہے۔ مقررہ وقت پر پہنچیں۔"
    q["footnotes"]="یہ صرف ایک آزمائشی مثال ہے۔"
    h["urdu"]="اگر پہنچنے میں دیر ہو تو دوسرے شخص کو اطلاع دیں۔"
    for obj,key in ((q,"arabic"),(q,"urdu"),(h,"urdu")):obj[key+"_sha256"]=sha(obj[key].encode())
    return e,ce.fixture_writer()
def local_background():
    # deterministic text-free geometric placeholder, not FLUX.
    im=Image.new("RGB",(W,H),"#234b3d");d=ImageDraw.Draw(im)
    for y in range(H):
        k=y/H;d.line((0,y,W,y),fill=(int(22+35*k),int(58+34*k),int(43+25*k)))
    for i in range(5):
        inset=35+i*20
        d.rounded_rectangle((inset,180+inset,W-inset,H-inset),radius=300,outline=(80+i*5,109+i*4,79+i*4),width=2)
    return im
def base(bg,n,*,review_preview=False):
    im=ImageOps.fit(bg,(W,H),method=Image.Resampling.LANCZOS)
    if n==1:
        # Keep the subject visible; use a continuous contrast gradient rather than
        # an opaque card over the entire photograph.
        mask=Image.new("L",(1,H));mask.putdata([int(160+55*(1-y/180)) if y<180 else int(45+105*max(0,(y-530)/820)) for y in range(H)])
        im=Image.composite(Image.new("RGB",(W,H),DARK),im,mask.resize((W,H)))
        d=ImageDraw.Draw(im)
        d.rounded_rectangle((M,610,W-M,1195),radius=36,fill=DARK)
        d.line((116,682,310,682),fill=GOLD,width=4)
    else:
        im=Image.blend(im,Image.new("RGB",(W,H),DARK),.57);d=ImageDraw.Draw(im)
        d.rounded_rectangle((M,142,W-M,1195),radius=38,fill=CREAM)
        d.line((104,218,976,218),fill=GOLD,width=3)
    blocks=[]
    block(d,"DeenFlow AI",(M,76,760,128),"bold",34,28,blocks,"brand",fill=CREAM)
    block(d,f"{n:02d} / 05",(815,76,W-M,128),"latin",30,24,blocks,"number",fill=CREAM,align="right")
    if review_preview:
        block(d,"Deeni taleem",(M,1210,650,1276),"latin",28,24,blocks,"footer",fill=CREAM)
    else:
        block(d,"Sirf azmaishi namoona",(M,1210,650,1276),"latin",28,24,blocks,"test_label",fill=CREAM)
    if n<5:
        block(d,"Agli slide dekhein",(660,1210,W-M,1276),"bold",28,24,blocks,"swipe",fill=CREAM,align="right")
    else:block(d,"Aaj se amal karein",(660,1210,W-M,1276),"bold",28,24,blocks,"closing",fill=CREAM,align="right")
    return im,d,blocks
def draw_slide(bg,slide,*,review_preview=False):
    n=slide["position"]
    if review_preview and n not in (1,4,5):raise VisualError("Review evidence requires separate exact renderer")
    im,d,b=base(bg,n,review_preview=review_preview)
    def txt(text,box,role,maximum,minimum,field,**kwargs):block(d,text,box,role,maximum,minimum,b,field,**kwargs)
    def heading(text):txt(text,(112,166,968,212),"bold",32,28,"heading",fill=MUTED)
    def evidence(text,box,role,maximum,minimum,field,record,key):
        txt(text,box,role,maximum,minimum,field,direction="rtl",align="right",source_id=record["id"],expected_hash=record.get(key+"_sha256",sha(text.encode())))
    def credits(record,top,with_grade=False):
        fields=["reference","grade","id","version","attribution","source_url","source_notice"] if with_grade else ["id","version","attribution","source_url","source_notice"]
        # Each exact source metadata value is separately tracked, never silently truncated.
        labels={"reference":"Hawala","grade":"Darja","id":"ID","version":"Nuskha","attribution":"Manba","source_url":"Link","source_notice":"Notice"}
        y=top
        for key in fields:
            value=record[key]
            if re.search(r"[\u0600-\u06ff]",value):
                txt(labels[key]+": "+value,(110,y,970,y+45),"urdu",28,23,"credit_"+key,direction="rtl",align="right",source_id=record["id"])
            else:
                txt(labels[key]+": "+value,(110,y,970,y+45),"latin",26,23,"credit_"+key,source_id=record["id"])
            b[-1]["source_value"]=value
            b[-1]["source_value_sha256"]=sha(value.encode())
            y+=48
    if n==1:
        txt("Mauzu ka taaruf",(116,633,964,674),"bold",28,24,"heading",fill="#e2c47c")
        txt(slide["title"],(116,710,964,945),"bold",82,44,"title",fill=CREAM)
        txt(slide["introduction"],(116,967,964,1158),"latin",43,32,"introduction",fill=CREAM)
    elif n==2:
        heading("Pehli farzi misaal")
        r=slide["record"]
        evidence(r["arabic"],(116,258,964,485),"arabic",68,42,"arabic",r,"arabic")
        d.line((112,510,968,510),fill=GOLD,width=2)
        evidence(r["urdu"],(116,540,964,770),"urdu",60,40,"urdu",r,"urdu")
        if r["footnotes"]:evidence(r["footnotes"],(116,790,964,875),"urdu",36,32,"footnotes",r,"footnotes")
        credits(r,905)
    elif n==3:
        heading("Doosri farzi misaal")
        r=slide["record"];d.rounded_rectangle((110,258,970,700),radius=28,fill="#e9e9d9")
        evidence(r["urdu"],(145,295,935,665),"urdu",68,40,"urdu",r,"urdu")
        credits(r,800,with_grade=True)
    elif n==4:
        heading("Mushtarka samajh")
        labels=((125,"Quran"),(610,"Hadith")) if review_preview else ((125,"Pehli misaal"),(610,"Doosri misaal"))
        for x,label in labels:
            d.rounded_rectangle((x,275,x+345,395),radius=22,fill="#dce7d8")
            txt(label,(x+12,307,x+333,376),"bold",32,28,"diagram_"+label,align="center")
        d.line((470,335,610,335),fill=GOLD,width=5);d.ellipse((528,323,552,347),fill=GOLD)
        txt("Mushtarka pehlu" if slide["relationship_kind"]=="THEMATIC" else "Seedha rabt",(130,435,950,505),"bold",42,34,"relation",align="center")
        txt(slide["text"],(130,560,950,1110),"latin",49,34,"understanding")
    elif n==5:
        heading("Rozmarrah amal")
        for i,action in enumerate(slide["actions"]):
            y=260+i*255
            d.rounded_rectangle((110,y,970,y+225),radius=28,fill="#dce7d8")
            d.ellipse((132,y+28,216,y+112),fill=DARK)
            txt(str(i+1),(150,y+45,200,y+101),"bold",38,30,"step_number",fill=CREAM,align="center")
            txt(action,(245,y+32,930,y+195),"latin",44,34,"action_"+str(i+1))
        txt(slide["cta"],(120,1040,960,1170),"bold",38,32,"cta",align="center")
    else:raise VisualError("Unknown slide")
    return im,b
def save_jpeg(im,path):
    for quality in (94,91,88,85,82,78,74):
        im.save(path,format="JPEG",quality=quality,optimize=True,subsampling=0,progressive=True)
        if path.stat().st_size<=300*1024:break
    size=path.stat().st_size
    if size>500*1024:raise VisualError("JPEG exceeds maximum size")
    return {"sha256":sha(path.read_bytes()),"bytes":size,"quality":quality,"target_size_met":150*1024<=size<=300*1024}
def validate(out,manifest):
    names=sorted(p.name for p in out.glob("*.jpg"))
    if names!=[f"slide-{n}.jpg" for n in range(1,6)]:raise VisualError("Expected five slide JPEGs")
    if [r["position"] for r in manifest["slides"]]!=list(range(1,6)):raise VisualError("Wrong manifest slide order")
    for row in manifest["slides"]:
        if row["file"]!=f"slide-{row['position']}.jpg":raise VisualError("Wrong manifest file order")
        if row["position"] in (2,3):
            required={"credit_id","credit_version","credit_attribution","credit_source_url","credit_source_notice","urdu"}
            required|={"arabic"} if row["position"]==2 else {"credit_reference","credit_grade"}
            if not required<={b["field"] for b in row["blocks"]}:raise VisualError("Required evidence block missing")
        p=out/row["file"]
        with Image.open(p) as im:
            if im.format!="JPEG" or im.size!=(W,H):raise VisualError("Wrong image format or size")
            im.verify()
        with Image.open(p) as im:im.load()
        if sha(p.read_bytes())!=row["sha256"]:raise VisualError("Image hash mismatch")
        for b in row["blocks"]:
            t=b["text"]
            if sha(t.encode())!=b["sha256"] or b["source_sha256"] is not None and b["source_sha256"]!=b["sha256"]:raise VisualError("Text checksum mismatch")
            if "source_value" in b and (sha(b["source_value"].encode())!=b["source_value_sha256"] or not t.endswith(b["source_value"])):raise VisualError("Metadata checksum mismatch")
            cursor=0
            for line in b["lines"]:
                if line["start"]!=cursor or not cursor<line["end"]<=len(t):raise VisualError("Noncontiguous text spans")
                cursor=line["end"]
            if cursor!=len(t):raise VisualError("Text span mismatch")
            x0,y0,x1,y1=b["region"]
            for l in b["lines"]:
                a,c,z,k=l["ink_box"]
                if not (x0<=a<=z<=x1 and y0<=c<=k<=y1):raise VisualError("Text region overflow")
    return True
def render(out,background=None,input_path=None):
    if not features.check_feature("raqm"):raise VisualError("Pillow RAQM shaping required")
    if input_path:
        p=Path(input_path)
        if p.stat().st_size>256*1024:raise VisualError("Input JSON too large")
        data=ce.strict_json(p.read_text(encoding="utf-8"))
        if set(data)!={"evidence","writer","draft"}:raise VisualError("Unexpected input envelope")
        e,w,draft=data["evidence"],data["writer"],data["draft"]
    else:
        e,w=fixture();draft=ce.assemble(e,w,synthetic=True)
    ce.verify_draft(e,w,draft,synthetic=True)
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    if background:
        p=Path(background);meta=json.loads((p.parent/"background.json").read_text())
        if meta.get("background_sha256")!=sha(p.read_bytes()) or meta.get("kind")!="SYNTHETIC":raise VisualError("Background provenance mismatch")
        with Image.open(p) as image:bg=image.convert("RGB")
        bg_kind="FLUX_UNREVIEWED";bg_sha=meta["background_sha256"]
    else:bg=local_background();bg_kind="DETERMINISTIC_PLACEHOLDER";bg_sha=sha(bg.tobytes())
    manifest={"kind":"SYNTHETIC","publishable":False,"mode":"DRY_RUN","visual_review":"HOLD","public_https":"NOT_TESTED","background_kind":bg_kind,"background_sha256":bg_sha,"draft_sha256":ce.digest(draft),"pillow_version":pillow_version,"raqm_version":features.version_feature("raqm"),"dimensions":[W,H],"slides":[]}
    for slide in draft["slides"]:
        im,blocks=draw_slide(bg,slide);name=f"slide-{slide['position']}.jpg"
        manifest["slides"].append({"position":slide["position"],"file":name,"blocks":blocks,**save_jpeg(im,out/name)})
    validate(out,manifest)
    (out/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    (out/"test-input.json").write_text(json.dumps({"evidence":e,"writer":w,"draft":draft},ensure_ascii=False,indent=2)+"\n")
    print("PHASE8_RENDER_PASS: five 1080x1350 readable JPEGs, exact input spans, glyph coverage and safe bounds; visual review HOLD")
    print("PHASE8_JPEG_BYTES "+json.dumps([r["bytes"] for r in manifest["slides"]]))
    return manifest
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out");p.add_argument("--background");p.add_argument("--input");a=p.parse_args()
    try:render(a.out,a.background,a.input)
    except (VisualError,ce.EditorialError,OSError) as e:sys.exit("BLOCKED: "+str(e))
