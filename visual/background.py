"""Phase 8 image adapter: one bounded call per explicitly confirmed attempt."""
import argparse,base64,io,json,os,sys,hashlib
from pathlib import Path
from PIL import Image,ImageOps
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import phase3_cloudflare as cf
MODEL="@cf/black-forest-labs/flux-1-schnell"
class VisualError(Exception):pass
def sha(data):return hashlib.sha256(data).hexdigest()
def decode_image(result):
    try:
        value=result["image"]
        if not isinstance(value,str) or len(value)>16*1024*1024:raise ValueError()
        raw=base64.b64decode(value,validate=True)
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ("PNG","JPEG","WEBP") or min(im.size)<256 or max(im.size)>4096 or getattr(im,"n_frames",1)!=1:raise ValueError()
            im.verify()
        with Image.open(io.BytesIO(raw)) as im:
            return ImageOps.exif_transpose(im).convert("RGB")
    except (KeyError,TypeError,ValueError,OSError,Image.DecompressionBombError):
        raise VisualError("Invalid or oversized image result") from None
def generate(out,attempt=0):
    if os.environ.get("FREE_PLAN_CONFIRMED")!="true":raise VisualError("Confirm current free plan and remaining quota first")
    if type(attempt) is not int or not 0<=attempt<=2:raise VisualError("Attempt must be 0, 1 or 2")
    out=Path(out)
    if out.exists():raise VisualError("Output already exists; no overwrite")
    prompt=(ROOT/"visual/prompts/background.txt").read_text().replace("{{TOPIC}}","Punctuality - neutral software test").replace("{{VISUAL_CONCEPT}}","Quiet geometric garden architecture, no people, large clean spaces")
    result=cf.api("/ai/run/"+MODEL,cf.secret("CLOUDFLARE_API_TOKEN"),"POST",{"prompt":prompt,"steps":4})
    image=decode_image(result)
    out.mkdir(parents=True,exist_ok=False)
    file=out/"background.jpg"
    image.save(file,format="JPEG",quality=94,optimize=True)
    meta={"kind":"SYNTHETIC","model":MODEL,"attempt":attempt,"steps":4,"dimensions":list(image.size),"prompt_sha256":sha(prompt.encode()),"background_sha256":sha(file.read_bytes()),"visual_review":"HOLD","publishable":False}
    (out/"background.json").write_text(json.dumps(meta,indent=2)+"\n")
    print("FLUX_RESPONSE_PASS: image decoded and JPEG saved; visual review HOLD")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out");p.add_argument("--attempt",type=int,default=0);a=p.parse_args()
    try:generate(a.out,a.attempt)
    except (VisualError,cf.SmokeError) as e:sys.exit("BLOCKED: "+str(e))
