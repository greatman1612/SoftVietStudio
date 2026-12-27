from pathlib import Path
import json, urllib.request, urllib.parse, concurrent.futures
from packaging.utils import parse_wheel_filename
from packaging.requirements import Requirement
from packaging.tags import cpython_tags,compatible_tags,mac_platforms
root=Path(__file__).resolve().parents[1]
lock=root/'payload/app/requirements-cpu.lock.txt'
entries=[]
for row in lock.read_text(encoding="utf-8-sig").splitlines():
    if not row or row.startswith("#"): continue
    name,urlhash=row.split(" @ ",1)
    url=urlhash.split(" --hash=",1)[0]
    _,version,_,_=parse_wheel_filename(urllib.parse.unquote(url.rsplit("/",1)[1]))
    entries.append((name,str(version)))
base_versions=dict(entries)
entries.extend([("sherpa-onnx","2.0.4"),("sherpa-onnx-core","2.0.4"),("numba","0.62.1"),("llvmlite","0.45.1"),("numpy","2.3.5"),("onnxruntime","1.23.2"),("coloredlogs","15.0.1"),("humanfriendly","10.0"),("sympy","1.14.0"),("mpmath","1.3.0"),("hf-xet","1.8.2")])
def fetch(pair):
    n,v=pair
    u=f"https://pypi.org/pypi/{n}/{v}/json"
    with urllib.request.urlopen(u,timeout=30) as r: data=json.load(r)
    return n,v,data["urls"],data.get("info",{}).get("requires_dist",[])
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as e:
    allmeta=list(e.map(fetch,entries))
def choose(meta,arch,major):
    n,v,urls,deps=meta
    platforms=list(mac_platforms(version=(major,0),arch=arch))
    allowed=list(cpython_tags(python_version=(3,13),abis=["cp313"],platforms=platforms))+list(compatible_tags(python_version=(3,13),interpreter="cp313",platforms=platforms))
    rank={tag:i for i,tag in enumerate(allowed)}
    candidates=[]
    for x in urls:
        if x.get("yanked") or not x["filename"].endswith(".whl"):continue
        try: *_,tags=parse_wheel_filename(x["filename"])
        except ValueError:continue
        score=min((rank[t] for t in tags if t in rank),default=999999)
        if score!=999999:candidates.append((score,x["filename"],x))
    return sorted(candidates,key=lambda v:(v[0],v[1]))[0][2] if candidates else None
overrides={"numba":"0.62.1","llvmlite":"0.45.1","numpy":"2.3.5","onnxruntime":"1.23.2"}
extras={"coloredlogs","humanfriendly","sympy","mpmath"}
base=dict(base_versions)
base.update({"sherpa-onnx":"2.0.4","sherpa-onnx-core":"2.0.4","hf-xet":"1.8.2"})
wheels={}
for arch in ("arm64","x86_64"):
    versions=dict(base)
    if arch=="x86_64":
        versions.update(overrides)
        versions.update({n:v for n,v in entries if n in extras})
    major=14
    env={"sys_platform":"darwin","platform_system":"Darwin","os_name":"posix","platform_machine":arch,"python_version":"3.13","python_full_version":"3.13.18","extra":""}
    unmet=[]
    for n,v in versions.items():
        meta=next(m for m in allmeta if m[0]==n and m[1]==v)
        for req in meta[3] or []:
            rr=Requirement(req)
            if rr.marker and not rr.marker.evaluate(env):continue
            k=rr.name.lower().replace("_","-")
            if k not in versions or (rr.specifier and not rr.specifier.contains(versions[k],prereleases=True)):
                unmet.append((n,req,versions.get(k)))
    if unmet: print("UNMET",arch,unmet,flush=True)
    rows=[]
    wheels[arch]=[]
    for n,v in sorted(versions.items()):
        meta=next(m for m in allmeta if m[0]==n and m[1]==v)
        x=choose(meta,arch,major)
        if not x:raise RuntimeError(f"Missing {arch} {n} {v}")
        if n.startswith("sherpa"):
            wheels[arch].append([x["filename"],x["url"],x["digests"]["sha256"],x["size"]])
        else:
            rows.append(f'{n} @ {x["url"]} --hash=sha256:{x["digests"]["sha256"]}')
    (root/'macos'/f'requirements-macos-{arch}.lock.txt').write_text(f'# macOS {major}+ CPython 3.13 {arch}; pinned official PyPI wheels\n'+'\n'.join(rows)+'\n',encoding="utf8")
    print(arch,len(rows),"wheels and",len(wheels[arch]),"Kokoro wheels")
(root/'macos'/'kokoro-wheels-macos.json').write_text(json.dumps(wheels,indent=2)+"\n",encoding="utf8")