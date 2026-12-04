"""Read-only Instagram Unified or legacy Login preflight. Never creates containers or posts."""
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
    config=json.loads((ROOT/"config/publisher_config.json").read_text())
    version=config["graph_version"]
    mode=config.get("login_mode","INSTAGRAM_LOGIN")
    hosts={"UNIFIED_LOGIN":"https://graph.facebook.com","INSTAGRAM_LOGIN":"https://graph.instagram.com"}
    if mode not in hosts or config["graph_host"]!=hosts[mode]:raise ValueError("META_HOST_MODE_MISMATCH")
    if not re.fullmatch(r"v[0-9]{2}\.0",version):raise ValueError("META_VERSION")
    base=hosts[mode]+"/"+version+"/"
    print("META_LOGIN_MODE: "+mode)
    def read(path):
        stage="LIMIT" if "/content_publishing_limit?" in path else "ACCOUNT"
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
    # Unified Login uses a system user; /me is not the Instagram account.
    me=read(expected+"?fields=id,username" if mode=="UNIFIED_LOGIN" else "me?fields=user_id,username")
    if str(me.get("id","") if mode=="UNIFIED_LOGIN" else me.get("user_id",me.get("id","")))!=expected or not me.get("username"):raise ValueError("META_ACCOUNT_MISMATCH")
    print("META_ACCOUNT_PASS: authenticated account ID matches; username present")
    limit=read(expected+"/content_publishing_limit?fields=config,quota_usage")
    data=limit.get("data")
    if not isinstance(data,list) or len(data)!=1 or not isinstance(data[0],dict) or not isinstance(data[0].get("config"),dict):raise ValueError("META_LIMIT_UNKNOWN")
    used,total=data[0].get("quota_usage"),data[0]["config"].get("quota_total")
    if type(used) is not int or type(total) is not int or used<0 or total<=0:raise ValueError("META_LIMIT_UNKNOWN")
    if used>=total:raise ValueError("META_QUOTA_EXHAUSTED")
    print("META_PUBLISHING_LIMIT_READ_PASS: available quota confirmed; no publication attempted")
    print("META_PREFLIGHT_COMPLETE: no container, publication, or token refresh attempted")
if __name__=="__main__":
    try:main()
    except ValueError as e:
        print("META_PREFLIGHT_HOLD: "+str(e) if str(e).startswith("META_") else "META_PREFLIGHT_HOLD: invalid response")
        sys.exit(1)
    except Exception:
        sys.exit("META_PREFLIGHT_HOLD: network or configuration error")
