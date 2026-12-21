"""Phase 4 shared read-only HTTP and source policy gates. Standard library only."""
import datetime
import hashlib
import json
import re
import time
import urllib.error
import urllib.request
import urllib.parse
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
class SourceError(Exception):
    pass
class RightsBlocked(SourceError):
    pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None
def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def config():
    return json.loads((ROOT/"config/source_config.json").read_text(encoding="utf-8"))
def publisher_read(url,limit):
    """Bounded alternate transport for a failed public publisher GET. No redirects."""
    host=urllib.parse.urlsplit(url)
    if (host.scheme!="https" or host.port not in (None,443) or host.username is not None
        or host.password is not None or not any(host.hostname==d or (host.hostname or "").endswith("."+d)
                                               for d in ("quranenc.com","hadeethenc.com"))):
        raise SourceError("Publisher origin rejected")
    provider="QURANENC" if host.hostname.endswith("quranenc.com") else "HADEETHENC"
    try:
        result=subprocess.run(["curl","-q","--silent","--ipv4","--proto","=https","--globoff",
                   "--max-time","35","--connect-timeout","10","--max-filesize",str(limit),
                   "--user-agent","DeenFlow-Research/1.0","--write-out","%{http_code}","--url",url],
                   stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=40,check=False)
    except (OSError,subprocess.TimeoutExpired):
        raise SourceError(provider+" network failure") from None
    if result.returncode:
        raise SourceError(provider+" network failure "+str(result.returncode))
    raw,code=result.stdout[:-3],result.stdout[-3:]
    if code!=b"200":
        raise SourceError(provider+" HTTP "+(code.decode() if code.isdigit() else "invalid"))
    if not raw or len(raw)>limit:raise SourceError("Publisher response size invalid")
    return raw

def http(url, *, data=None, headers=None, attempts=3):
    if not url.startswith("https://"):
        raise SourceError("HTTPS required")
    h={"User-Agent":"DeenFlow-Research/1.0","Accept":"application/json"}
    h.update(headers or {})
    for i in range(attempts):
        try:
            req=urllib.request.Request(url,data=data,headers=h)
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=25) as r:
                raw=r.read(5*1024*1024+1)
                if len(raw)>5*1024*1024 or not raw:
                    raise SourceError("Empty or oversized source response")
                return raw
        except urllib.error.HTTPError as e:
            if e.code not in (429,500,502,503,504) or i==attempts-1:
                raise SourceError("Source HTTP "+str(e.code)) from None
            delay=e.headers.get("Retry-After","") if e.headers else ""
            if delay and (not delay.isdigit() or int(delay)>15):
                raise SourceError("Source retry window exceeds bounded retry budget") from None
            time.sleep(max(int(delay or 0),2**i))
        except (urllib.error.URLError,TimeoutError):
            if i==attempts-1:
                if data is None and not headers and urllib.parse.urlsplit(url).hostname in ("quranenc.com","hadeethenc.com"):
                    return publisher_read(url,5*1024*1024)
                raise SourceError("Source network failure") from None
            time.sleep(2**i)
    raise SourceError("Source unavailable")
def read_json(url, **kwargs):
    raw=http(url,**kwargs)
    try:
        value=json.loads(raw)
    except (ValueError,UnicodeError):
        raise SourceError("Invalid source JSON") from None
    if not isinstance(value,(dict,list)):
        raise SourceError("Unexpected JSON type")
    return value,sha(raw)
def required_text(obj,key):
    value=obj.get(key) if isinstance(obj,dict) else None
    if not isinstance(value,str) or not value.strip():
        raise SourceError("Missing source field: "+key)
    return value
def positive_id(value):
    if type(value) not in (int,str) or not re.fullmatch(r"[1-9][0-9]{0,9}",str(value)):
        raise SourceError("Invalid source identifier")
    return str(value)
def rights_gate(name, cfg=None, registry=None):
    cfg=config() if cfg is None else cfg
    registry=json.loads((ROOT/"config/source_rights_registry.json").read_text(encoding="utf-8")) if registry is None else registry
    entry=cfg["translations"][name]
    # Double gate: edition-specific reviewed record plus registry approval.
    fields=("edition","translator","publisher","version","attribution","evidence_id","reviewed_at","terms_url","source_url")
    if (entry.get("romanization_permission")!="APPROVED" or
        entry.get("social_media_permission")!="APPROVED" or
        entry.get("original_language")!="Urdu" or entry.get("output_script")!="Roman Urdu" or
        entry.get("attribution_required") is not True or
        any(not isinstance(entry.get(k),str) or not entry[k].strip() for k in fields)):
        raise RightsBlocked("Translation rights unconfirmed: "+name)
    matches=[s for s in registry["sources"] if s.get("source_id")==entry.get("source_id") and entry.get("source_id")]
    if len(matches)!=1:
        raise RightsBlocked("Approved edition missing from registry: "+name)
    row=matches[0]
    if (row.get("status")!="APPROVED" or row.get("roman_script_permission")!="APPROVED" or
        row.get("social_media_permission")!="APPROVED" or
        any(row.get(k)!=entry.get(k) for k in ("edition","version","evidence_id","translator","publisher","attribution","terms_url","source_url","reviewed_at"))):
        raise RightsBlocked("Registry evidence mismatch: "+name)
    return entry
