"""Independent session supervisor. Creating a server never creates a GPU."""
import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import socket
import time
from .state import ROOT, save, read

SERVICE = ROOT/'tools/cloud_workflow/service.py'
TERMINAL = {'JOB_STATE_SUCCEEDED', 'JOB_STATE_FAILED', 'JOB_STATE_CANCELLED', 'JOB_STATE_EXPIRED'}

def runtime_for_cap(cap, hourly):
    if not 4 <= cap <= 20 or hourly <= 0: raise ValueError('Session cap must be $4–$20')
    return min(5400, int((cap-0.5)*0.85/hourly*3600))

def main():
    p=argparse.ArgumentParser();p.add_argument('directory');a=p.parse_args()
    directory=__import__('pathlib').Path(a.directory); config=read(directory/'config.json')
    fallback=Path('/tmp/flipper-cloud-sdk/google-cloud-sdk/bin/gcloud')
    if fallback.exists() and not __import__('shutil').which('gcloud'): os.environ.setdefault('FLIPPER_GCLOUD_BIN',str(fallback))
    spec=importlib.util.spec_from_file_location('studio_service',SERVICE);svc=importlib.util.module_from_spec(spec);spec.loader.exec_module(svc)
    gateway=None
    def status(state, **kwargs): save(directory/'status.json',dict(state=state,pid=os.getpid(),cap=config['cap'],**kwargs))
    def command(mode, *extra):
        return [sys.executable,str(SERVICE),mode,'--prefix',config['prefix'],'--evidence',str(directory),*extra]
    try:
        receipt=read(directory/'submission.json')
        intent=read(directory/'submit_intent.json')
        if intent and not receipt:
            status('reconciling submission')
            cursor='';matches=[]
            while True:
                url=f'https://{svc.REGION}-aiplatform.googleapis.com/v1/projects/{svc.PROJECT}/locations/{svc.REGION}/customJobs?pageSize=100'
                if cursor: url+='&pageToken='+__import__('urllib.parse',fromlist=['quote']).quote(cursor)
                page=svc.api(url)
                for candidate in page.get('customJobs',[]):
                    pools=candidate.get('jobSpec',{}).get('workerPoolSpecs',[])
                    if any(config['prefix'] in pool.get('containerSpec',{}).get('args',[]) for pool in pools):matches.append(candidate)
                cursor=page.get('nextPageToken')
                if not cursor:break
            if len(matches)!=1:raise RuntimeError('Submission outcome unresolved. Reconnect later; a duplicate job will not be submitted.')
            receipt=matches[0];save(directory/'submission.json',receipt)
        if receipt:
            if not intent:raise RuntimeError('Missing budget intent for existing cloud job')
            quote={'hourly_usd':intent['hourly_usd']};runtime=intent['max_running_seconds']
        else:
            with socket.socket() as probe:
                probe.bind(('127.0.0.1',8766))
            status('checking price and checkpoint')
            quote=svc.preflight(directory);runtime=runtime_for_cap(config['cap'],quote['hourly_usd'])
            if runtime<600: raise ValueError('Cap insufficient for this machine')
            if (directory/'stop').exists(): status('stopped');return
            status('submitting', hourly_usd=quote['hourly_usd'])
            subprocess.run(command('submit','--runtime-seconds',str(runtime),'--prior-spend-usd','0','--compute-cap-usd',str(config['cap'])),check=True,timeout=180)
        job=read(directory/'submission.json');intent=read(directory/'submit_intent.json')
        url=f'https://{svc.REGION}-aiplatform.googleapis.com/v1/'+job['name']
        gateway=subprocess.Popen(command('gateway'),start_new_session=True)
        while True:
            try:
                remote=svc.api(url);save(directory/'job_latest.json',remote)
                elapsed=max(0,time.time()-intent['submitted_unix']);estimate=elapsed*quote['hourly_usd']/3600
                if remote['state'] in TERMINAL:
                    status('stopped',job_state=remote['state'],estimated_usd=estimate,job_name=job['name']);break
                stopping=(directory/'stop').exists() or elapsed>=runtime-60 or gateway.poll() is not None
                if stopping: svc.api(url+':cancel','POST',{})
                worker=svc.get(config['prefix']+'/status.json') or {}
                status('stopping' if stopping else worker.get('state',remote['state']),estimated_usd=estimate,hourly_usd=quote['hourly_usd'],deadline=intent['submitted_unix']+runtime,job_name=job['name'])
            except Exception as exc:
                # Keep supervising after a transient control-plane failure.
                status('monitor reconnecting',error=type(exc).__name__,job_name=job['name'])
            time.sleep(5)
    except Exception as exc:
        status('needs reconciliation' if (directory/'submit_intent.json').exists() else 'error',error=str(exc))
    finally:
        if gateway: gateway.terminate()

if __name__=='__main__':main()
