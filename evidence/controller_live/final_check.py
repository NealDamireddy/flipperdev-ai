import json,sys,os,importlib.metadata
from pathlib import Path
import flipper_hardware
from flipper_hardware.device import Device
from flipper_hardware.verification import _stat
out=Path(sys.argv[1]);out.mkdir()
with Device("/dev/cu.usbmodemflip_Risamipl1",out,fixture_roots=[]) as d:
 result={"probe":d.probe(),"loader":d.command("loader_info"),"remote":_stat(d,"/ext/apps/Tools/hw_verify_campaign_counter.fap")}
result["runtime"]={"python":sys.executable,"module":flipper_hardware.__file__,"cwd":os.getcwd(),"version":importlib.metadata.version("flipper-hardware-harness"),"codex_env_present":any(k.startswith("CODEX_") for k in os.environ),"api_key_env_present":any("API_KEY" in k for k in os.environ)}
(out/"final.json").write_text(json.dumps(result,indent=2)+"\n")
assert result["remote"]["absent"]
assert result["loader"]["output"]=="No application is running"
print("Fresh connection confirms idle loader and absent temporary app")
