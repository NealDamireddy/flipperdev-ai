"""One authorized allocation; run comparison and shut it down without chat/UI coordination."""
import argparse,json,os,subprocess,sys,time,urllib.request
from pathlib import Path

p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--prefix',required=True);p.add_argument('--runner',choices=['comparison','run_controller'],default='comparison');p.add_argument('--prior-spend-usd',type=float,default=0);a=p.parse_args()
root=Path(__file__).resolve().parents[2];cloud=a.out/'cloud';cloud.mkdir(parents=True,exist_ok=True)
service=root/'tools/cloud_workflow/service.py';comparison=root/'tools/cloud_workflow'/(a.runner+'.py')
def call(mode,*extra):return subprocess.run([sys.executable,str(service),mode,'--prefix',a.prefix,'--evidence',str(cloud),*extra],check=True)
call('preflight')
children=[]
try:
    call('submit','--runtime-seconds','5400','--prior-spend-usd',str(a.prior_spend_usd))
    for mode in ('watchdog','gateway'):
        log=(cloud/(mode+'.log')).open('a')
        proc=subprocess.Popen([sys.executable,str(service),mode,'--prefix',a.prefix,'--evidence',str(cloud)],stdout=log,stderr=subprocess.STDOUT)
        children.append(proc);(cloud/(mode+'.pid')).write_text(str(proc.pid))
    for _ in range(30):
        try:
            urllib.request.urlopen('http://127.0.0.1:8766/health',timeout=10).close();break
        except OSError:time.sleep(1)
    subprocess.run([sys.executable,str(comparison),'batch','--out',str(a.out),'--cloud',str(cloud),'--prefix',a.prefix],check=True,timeout=5100)
finally:
    if (cloud/'submission.json').exists():
        try:call('stop')
        except Exception as e:print('Stop request error',type(e).__name__,flush=True)
        for _ in range(18):
            try:
                call('status');state=json.loads((cloud/'job_latest.json').read_text())['state']
                if state in ('JOB_STATE_SUCCEEDED','JOB_STATE_FAILED','JOB_STATE_CANCELLED','JOB_STATE_EXPIRED'):break
            except Exception as e:print('Cleanup status error',type(e).__name__,flush=True)
            time.sleep(10)
    for proc in children:
        if proc.poll() is None:proc.terminate()
    print('Comparison runner finished; inspect cloud/job_latest.json before asserting cleanup.',flush=True)
