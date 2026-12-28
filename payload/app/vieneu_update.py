
"""Opt-in/out release metadata check. Never downloads or runs an installer."""
from __future__ import annotations
import json
import os
import re
import tempfile
import time
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler

API_URL="https://api.github.com/repos/greatman1612/SoftVietStudio/releases/latest"
RELEASES_URL="https://github.com/greatman1612/SoftVietStudio/releases"
MAX_RESPONSE=384*1024
CACHE_SECONDS=30*60
FAILURE_SECONDS=15*60

def version_tuple(value):
    if not isinstance(value,str) or not re.fullmatch(r"v?(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})",value):
        return None
    return tuple(map(int,value.removeprefix("v").split(".")))

def release_url(tag):
    if version_tuple(tag) is None:raise ValueError("Invalid release tag")
    return RELEASES_URL+"/tag/"+tag

def result_for(current,tag):
    a,b=version_tuple(current),version_tuple(tag)
    if a is None or b is None:return {"status":"unavailable"}
    return dict(status="available" if b>a else "ahead" if b<a else "current",tag=tag,version=tag.removeprefix("v"))

def parse_release(raw,current):
    if not isinstance(raw,dict) or raw.get("draft") is not False or raw.get("prerelease") is not False:
        return {"status":"unavailable"}
    tag=raw.get("tag_name")
    if version_tuple(tag) is None:return {"status":"unavailable"}
    # Construct a pinned official repository link, never trust URL or command from response.
    return result_for(current,tag)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

def check_release(current,opener=None):
    """One public HTTPS GET, fixed host/path and user agent; failures stay offline-safe."""
    try:
        opener=opener or build_opener(NoRedirect())
        req=Request(API_URL,headers={"Accept":"application/vnd.github+json","User-Agent":"SoftVietStudio-Update-Check"})
        with opener.open(req,timeout=5) as response:
            raw=response.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE:return {"status":"unavailable"}
        return parse_release(json.loads(raw),current)
    except Exception:
        return {"status":"unavailable"}

def load_settings(directory):
    path=Path(directory)/"studio-updates.json"
    try:
        with path.open("rb") as f:raw=f.read(16385)
        if len(raw)>16384:raise ValueError("oversize")
        data=json.loads(raw)
        if not isinstance(data,dict):raise ValueError("invalid")
    except (OSError,ValueError,TypeError):data={}
    checked=data.get("checked_at",0)
    if type(checked) not in (int,float) or not 0<=checked<=time.time()+60:checked=0
    tag=data.get("tag")
    return dict(auto=data.get("auto") is not False,checked_at=checked,
                tag=tag if version_tuple(tag) is not None else None,
                failed=data.get("failed") is True)

def save_settings(directory,settings):
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf8",dir=directory,prefix=".studio-updates-",delete=False) as f:
            tmp=Path(f.name);json.dump(settings,f)
            f.flush();os.fsync(f.fileno())
        os.replace(tmp,Path(directory)/"studio-updates.json")
        return True
    except OSError:
        if tmp is not None:
            try:tmp.unlink(missing_ok=True)
            except OSError:pass
        return False

def cached_result(settings,current,now=None):
    now=time.time() if now is None else now
    age=now-settings.get("checked_at",0)
    limit=FAILURE_SECONDS if settings.get("failed") else CACHE_SECONDS
    if 0<=age<limit:
        if settings.get("failed"):
            return {"status":"unavailable"}
        if settings.get("tag"):return result_for(current,settings["tag"])
    return None

