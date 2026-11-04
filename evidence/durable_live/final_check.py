import json,sys,os,importlib.metadata
from pathlib import Path
import flipper_hardware
from flipper_hardware.device import Device
from flipper_hardware.verification import _stat
out=Path(sys.argv[1]); out.mkdir()
paths=["/ext/apps/Tools/hw_verify_job_"+m+".fap" for m in ["partial_upload","case_wait","cleanup_uninstall"]]+["/ext/apps_data/hw_verify_pomodoro"]
with Device("/dev/cu.usbmodemflip_Risamipl1",out,fixture_roots=["/ext/apps_data/hw_verify_pomodoro"]) as d:
 result={"probe":d.probe(),"loader":d.command("loader_info"),"paths":[_stat(d,p) for p in paths]}
result["runtime"]={"python":sys.executable,"module":flipper_hardware.__file__,"cwd":os.getcwd(),"version":importlib.metadata.version("flipper-hardware-harness"),"codex_env_present":any(k.startswith("CODEX_") for k in os.environ),"api_key_env_present":any("API_KEY" in k for k in os.environ)}
(out/"final.json").write_text(json.dumps(result,indent=2))
assert all(p["absent"] for p in result["paths"])
assert result["loader"]["output"]=="No application is running"
print(json.dumps(result,indent=2))
