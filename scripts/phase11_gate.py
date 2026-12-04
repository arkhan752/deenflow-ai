"""Offline Phase 11 fixture acceptance. Never authorizes production."""
import hashlib,json
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
def require(condition,label):
    if not condition: raise RuntimeError(label)
def main():
    date="2026-12-05"
    m=json.loads((ROOT/"site/test/manifest"/(date+".json")).read_text())
    require(m["kind"]=="SYNTHETIC" and m["status"]=="DRY_RUN" and m["publishable"] is False,"FIXTURE_GATE")
    require([s["position"] for s in m["slides"]]==list(range(1,6)),"SLIDE_ORDER")
    for s in m["slides"]:
        name=f"slide-{s['position']}.jpg"
        require(s["url"]==f"https://arkhan752.github.io/deenflow-ai/test/media/{date}/{name}","URL_GATE")
        p=ROOT/"site/test/media"/date/name
        require(hashlib.sha256(p.read_bytes()).hexdigest()==s["sha256"],"HASH_GATE")
        with Image.open(p) as im:
            require(im.format=="JPEG" and im.size==(1080,1350) and s["dimensions"]==[1080,1350],"JPEG_GATE")
            im.verify()
        with Image.open(p) as im: im.load()
    c=json.loads((ROOT/"config/publisher_config.json").read_text())
    a=json.loads((ROOT/"config/automation_config.json").read_text())
    require(c["mode"]=="DRY_RUN" and c["publishing_enabled"] is False and c["live_transport_enabled"] is False,"PUBLISH_GATE")
    require(all(a[k] is False for k in ("automatic_ai_enabled","production_reservation_enabled","production_publishing_enabled")),"GENERATION_GATE")
    print("PHASE11_FIXTURE_PASS: five exact archived JPEGs; launch gates closed")
    print("PHASE11_PRODUCTION_HOLD: live content, actual Meta publish, supervised review not certified")
if __name__=="__main__":main()
