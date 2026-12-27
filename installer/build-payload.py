from pathlib import Path
import zipfile,hashlib,json
root=Path(__file__).resolve().parent.parent
source=root/"payload"/"app"
files=["HUONG-DAN.txt","vieneu_studio.py","vieneu_studio_core.py","vieneu_voice_library.py","vieneu_studio_backend.py","kokoro_engine.py","licenses/Kokoro-LICENSE.txt","licenses/Sherpa-ONNX-LICENSE.txt","licenses/Kokoro-NOTICE.txt","licenses/VieNeu-LICENSE.txt","licenses/VieNeu-NOTICE.txt","studio-assets/softviet-logo.png","studio-assets/softviet.ico"]
manifest=[]
with zipfile.ZipFile(root/"installer"/"payload.zip","w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for name in files:
        p=source/name
        assert p.is_file() and 0<p.stat().st_size<1024*1024, p
        blob=p.read_bytes()
        info=zipfile.ZipInfo(name, date_time=(2026,12,27,0,0,0)); info.compress_type=zipfile.ZIP_DEFLATED
        z.writestr(info,blob)
        manifest.append({"path":name,"bytes":len(blob),"sha256":hashlib.sha256(blob).hexdigest()})
(root/"installer"/"payload-manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
print("Packaged",len(files),"whitelisted app files.")
