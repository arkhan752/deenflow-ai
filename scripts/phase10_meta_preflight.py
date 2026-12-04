"""Read-only Instagram Login preflight. Never creates containers or posts."""
import json,os,re,sys,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def main():
    token=os.environ.get("META_ACCESS_TOKEN","").strip()
    expected=os.environ.get("META_IG_USER_ID","").strip()
    if not token or not expected:
        print("META_PREFLIGHT_HOLD: missing "+", ".join(k for k,v in (("META_ACCESS_TOKEN",token),("META_IG_USER_ID",expected)) if not v))
        sys.exit(1)
    if not re.fullmatch(r"[0-9]{1,32}",expected):raise ValueError("META_ID_FORMAT")
    version=json.loads((ROOT/"config/publisher_config.json").read_text())["graph_version"]
    if not re.fullmatch(r"v[0-9]{2}\.0",version):raise ValueError("META_VERSION")
    base="https://graph.instagram.com/"+version+"/"
    def read(path):
        stage="ACCOUNT" if path.startswith("me?") else "LIMIT"
        req=urllib.request.Request(base+path,headers={"Authorization":"Bearer "+token,"Accept":"application/json","User-Agent":"DeenFlow-ReadOnly/1.0"})
        try:
            with urllib.request.build_opener(NoRedirect()).open(req,timeout=20) as r:
                raw=r.read(32769)
                if r.status!=200 or len(raw)>32768:raise ValueError("META_RESPONSE")
                data=json.loads(raw)
                if "error" in data:raise ValueError("META_ERROR")
                return data
        except urllib.error.HTTPError as e:
            # Only bounded numeric provider codes; never log message, URL, or credentials.
            code=subcode="UNKNOWN"
            try:
                err=json.loads(e.read(32769)).get("error",{})
                def numeric(v):return str(v) if type(v) is int and 0<=v<=9999999 else "UNKNOWN"
                code=numeric(err.get("code"));subcode=numeric(err.get("error_subcode"))
            except Exception:pass
            finally:e.close()
            raise ValueError(f"META_{stage}_HTTP_{e.code}_CODE_{code}_SUBCODE_{subcode}") from None
    me=read("me?fields=user_id,username")
    if str(me.get("user_id",me.get("id","")))!=expected or not me.get("username"):raise ValueError("META_ACCOUNT_MISMATCH")
    print("META_ACCOUNT_PASS: authenticated account ID matches; username present")
    limit=read(expected+"/content_publishing_limit?fields=config,quota_usage")
    if not isinstance(limit.get("data"),list) or not limit["data"]:raise ValueError("META_LIMIT_UNKNOWN")
    print("META_PUBLISHING_LIMIT_READ_PASS: read access only; actual publish permission not established")
    print("META_PREFLIGHT_COMPLETE: no container, publication, or token refresh attempted")
if __name__=="__main__":
    try:main()
    except ValueError as e:
        print("META_PREFLIGHT_HOLD: "+str(e) if str(e).startswith("META_") else "META_PREFLIGHT_HOLD: invalid response")
        sys.exit(1)
    except Exception:
        sys.exit("META_PREFLIGHT_HOLD: network or configuration error")
