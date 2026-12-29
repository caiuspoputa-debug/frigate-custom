"""First-run local migration. Never query another NVR or print its config."""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from ruamel.yaml import YAML

def seed_faces(src, dst):
    if dst.exists() or not src.is_dir() or src.is_symlink():
        return 0
    dst.parent.mkdir(parents=True,exist_ok=True)
    count=0
    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        stage=Path(tmp)/"faces"
        for folder in src.iterdir():
            if folder.name.startswith(".") or folder.name=="train" or folder.is_symlink() or not folder.is_dir():
                continue
            for image in folder.iterdir():
                if (image.is_symlink() or not image.is_file() or image.name.startswith(".")
                        or image.suffix.lower() not in (".webp",".jpg",".jpeg",".png")
                        or not 0<image.stat().st_size<=10000000):
                    continue
                target=stage/folder.name/image.name
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(image,target)
                count+=1
        if count:
            stage.rename(dst)
    return count

def prepare(data,preview,camera):
    cameras=data.get("cameras") or {}
    if not cameras or any(host in str(data) for host in ("ccab4aaf-frigate","ccc84268-frigate-")):
        raise ValueError("Missing or dependent source")
    face=data.setdefault("face_recognition",{})
    face.update(enabled=True,custom_model="intel",custom_full_retry=True,custom_yunet_width=640,
                retry_diagnostics=True)
    if camera:
        if camera not in cameras:
            raise ValueError("Unknown camera")
        face.update(retry_cameras=[camera],retry_unknown_seconds=1,retry_known_seconds=10)
    if preview:
        if not camera and len(cameras)>1:
            raise ValueError("Select one camera")
        if camera:
            data["cameras"]={camera:cameras[camera]}
        for section in ("camera_groups","notifications","classification"):
            data.pop(section,None)
        data["database"]={"path":"/config/preview-frigate.db"}
        for obj in [data,*data["cameras"].values()]:
            obj["record"]={"enabled":False}
            obj["snapshots"]={"enabled":False}
            obj.pop("onvif",None)
            obj.pop("notifications",None)
        data["mqtt"]={"enabled":False}
        face["save_attempts"]=0
        # Diagnostic operating point only. Never copy these values to production.
        face.update(custom_min_cosine=.55,custom_min_margin=.25,recognition_threshold=.55,unknown_score=.50)
    return data

def handover(data,camera):
    if not camera or camera not in (data.get("cameras") or {}):
        raise ValueError("Select an existing camera")
    if any(host in str(data) for host in ("ccab4aaf-frigate","ccc84268-frigate-")):
        raise ValueError("Dependent source")
    if not any(d.get("type")=="edgetpu" and d.get("device","usb")=="usb"
               for d in data.get("detectors",{}).values()):
        raise ValueError("Missing USB Coral")
    if not data["mqtt"].setdefault("enabled",True):
        raise ValueError("Source MQTT disabled")
    face=data["face_recognition"]
    if not face.get("enabled") or face.get("custom_model","native")!="native":
        raise ValueError("Native recognition required")
    return data


def migrate(config,preview,camera,mode=None):
    target=config/"config.yml"
    alt=config/"config.yaml"
    marker=config/".custom-mode"
    mode=mode or ("preview" if preview else "active")
    if marker.is_file() and marker.read_text()==mode and (target.exists() or alt.exists()):
        return
    # A local copy from the original application can retain its original filename.
    if not marker.exists() and not any((config/n).exists() for n in ("original.yml","original.yaml")):
        inputs=[p for p in (target,alt) if p.is_file() and not p.is_symlink()]
        if len(inputs)==1:
            inputs[0].rename(config/"original.yml")
    sources=[config/n for n in ("original.yml","original.yaml") if (config/n).is_file()]
    if len(sources)!=1 or sources[0].is_symlink() or alt.exists():
        raise ValueError("Provide a single original.yml")
    if target.exists() and not marker.exists():
        raise ValueError("Existing configuration needs explicit migration")
    saved=config/("saved-"+mode+".yml")
    yaml=YAML()
    yaml.preserve_quotes=True
    if saved.is_file():
        new=saved.read_text(encoding="utf-8")
    else:
        import io
        source=yaml.load(sources[0].read_text(encoding="utf-8"))
        obj=handover(source,camera) if mode=="handover" else prepare(source,preview,camera)
        out=io.StringIO()
        yaml.dump(obj,out)
        new=out.getvalue()
    if target.exists():
        prev=marker.read_text()
        if prev not in ("preview","active","handover"):
            raise ValueError("Invalid mode")
        shutil.copyfile(target,config/("saved-"+prev+".yml"))
    tmp=config/".custom.tmp"
    tmp.write_text(new,encoding="utf-8")
    tmp.replace(target)
    marker.write_text(mode)

def configure_journal():
    path=Path("/usr/local/nginx/conf/nginx.conf")
    src=path.read_text()
    if "location ^~ /custom-journal/" in src:
        return
    anchor="        include listen.conf;"
    if src.count(anchor)!=1:
        raise RuntimeError("Unexpected nginx configuration")
    src=src.replace(anchor,anchor+"""
        location ^~ /custom-journal/ {
            allow 172.30.32.2;
            deny all;
            if ($http_x_ingress_path = "") { return 403; }
            client_max_body_size 1k;
            access_log off;
            proxy_pass http://127.0.0.1:8764/;
        }""")
    path.write_text(src)
    index=Path("/opt/frigate/web/index.html")
    html=index.read_text()
    if 'custom-journal/' not in html:
        index.write_text(html.replace("</body>", """<script>
        if (window.baseUrl && window.baseUrl.includes('/api/hassio_ingress/')) {
          const link=document.createElement('a');
          link.href=window.baseUrl+'custom-journal/';
          link.textContent='Jurnal facial';
          link.style.cssText='position:fixed;right:15px;bottom:32px;background:#075d59;color:white;padding:8px 13px;border-radius:20px;z-index:90;font:600 14px system-ui';
          document.body.appendChild(link);
        }
        </script></body>"""))

def start():
    options=json.loads(Path("/data/options.json").read_text())
    preview=options["mode"]=="preview"
    if options["mode"] not in ("preview","active","handover"):
        raise ValueError("Invalid mode")
    cfg=Path("/config")
    migrate(cfg,preview,options.get("preview_camera",""),options["mode"])
    if options["mode"]=="handover":
        handover(YAML().load((cfg/"config.yml").read_text(encoding="utf8")),options["preview_camera"])
        if options.get("intel_primary") is True:
            configure_journal()
            print("CUSTOM Intel control, Large diagnostics only",flush=True)
        else:
            print("CUSTOM native control, Intel diagnostics only",flush=True)
    storage=Path("/data/custom-media")
    storage.mkdir(exist_ok=True)
    dest=Path("/media/frigate")
    dest.parent.mkdir(exist_ok=True)
    if dest.is_dir() and not dest.is_symlink():
        dest.rmdir()  # only an empty image directory may be replaced
    if not dest.is_symlink():
        dest.symlink_to(storage,target_is_directory=True)
    if dest.resolve()!=storage:
        raise ValueError("Invalid media directory")
    if options.get("import_faces"):
        print("CUSTOM enrolled images imported",seed_faces(Path("/seed/frigate/clips/faces"),storage/"clips/faces"),flush=True)
    print("CUSTOM starting",options["mode"],flush=True)
    os.umask(0o022)
    os.execv("/init",["/init"])

if __name__=="__main__":
    try:
        os.umask(0o077)
        start()
    except Exception as exc:
        sys.exit("CUSTOM startup failed ("+type(exc).__name__+"). Check original.yml, preview_camera, storage and mode. No source data logged.")
