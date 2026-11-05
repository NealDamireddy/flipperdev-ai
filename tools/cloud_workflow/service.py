"""Temporary IAM-backed HTTP gateway to a deadline-bounded Vertex vLLM worker.

No public GPU ingress or copied credentials. Cloud Storage is a transport mailbox;
the GPU uses the real vLLM Chat Completions server. Shutdown ends the billed job.
"""
import argparse
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

PROJECT='858144719257'
REGION='us-central1'
BUCKET='flipperdev-qwen38-tuning-e1d3332f'
CHECKPOINT='oom-diagnostic-full381-1ep/output/postprocess/node-0/checkpoints/final/'
EXPECTED='acacfd82f470ea5e21753175dfbf856efebf3129ef83a3012342a77682feae32'
IMAGE='us-docker.pkg.dev/vertex-ai/vertex-vision-model-garden-dockers/pytorch-vllm-serve@sha256:ea0192b6f98eb126b0c37ff23810856f64ddf2558f5c5efe94d7c31150e5b196'
GCLOUD=os.environ.get('FLIPPER_GCLOUD_BIN','gcloud')
_token=None
_token_time=0


def api(url,method='GET',body=None,raw=None):
    global _token,_token_time
    if not _token or time.time()-_token_time>1800:
        _token=subprocess.run([GCLOUD,'auth','print-access-token'],capture_output=True,text=True,check=True,timeout=30).stdout.strip();_token_time=time.time()
    request=urllib.request.Request(url,method=method,data=raw if raw is not None else (json.dumps(body).encode() if body is not None else None),headers={'Authorization':'Bearer '+_token,'Content-Type':'application/json'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request,timeout=60) as response:
                data=response.read()
                return json.loads(data) if data else {}
        except urllib.error.HTTPError as exc:
            if method!='GET' or exc.code not in (429,500,502,503,504) or attempt==2:raise
            time.sleep(1+attempt)
        except (TimeoutError, urllib.error.URLError, ConnectionError):
            if method != 'GET' or attempt == 2:raise
            time.sleep(1+attempt)



def put(key,value):
    url='https://storage.googleapis.com/upload/storage/v1/b/'+BUCKET+'/o?'+urllib.parse.urlencode({'uploadType':'media','name':key,'ifGenerationMatch':'0'})
    return api(url,'POST',raw=json.dumps(value).encode())


def get(key):
    try:return api('https://storage.googleapis.com/storage/v1/b/'+BUCKET+'/o/'+urllib.parse.quote(key,safe='')+'?alt=media')
    except urllib.error.HTTPError as e:
        if e.code==404:return None
        raise



def preflight(evidence):
    wanted={'15A7-BDE1-23EB':12,'E7EA-78F1-B4BA':170,'8FFC-6CDE-24D7':1,'A005-98FE-36CC':200}
    found={};cursor=''
    while True:
        url='https://cloudbilling.googleapis.com/v1/services/C7E2-9256-1C43/skus?currencyCode=USD&pageSize=5000'+('&pageToken='+urllib.parse.quote(cursor) if cursor else '')
        page=api(url)
        for sku in page.get('skus',[]):
            if sku['skuId'] not in wanted:continue
            if REGION not in sku.get('serviceRegions',[]):raise ValueError('Price region mismatch')
            info=sorted(sku['pricingInfo'],key=lambda x:x['effectiveTime'])[-1];expr=info['pricingExpression'];tiers=expr['tieredRates']
            if len(tiers)!=1 or float(tiers[0].get('startUsageAmount',0))!=0:raise ValueError('Unsupported pricing tier')
            money=tiers[0]['unitPrice']
            if money['currencyCode']!='USD':raise ValueError('Expected USD quote')
            value=int(money.get('units',0))+int(money.get('nanos',0))/1e9;unit=expr['usageUnit']
            if unit in ('h','GiBy.h'):hour=value
            elif unit=='GiBy.mo':hour=value/730
            else:raise ValueError('Unsupported billing unit')
            found[sku['skuId']]={'description':sku['description'],'effectiveTime':info['effectiveTime'],'usageUnit':unit,'unit_price':value,'quantity':wanted[sku['skuId']],'hourly_component':hour*wanted[sku['skuId']]}
        cursor=page.get('nextPageToken')
        if not cursor:break
    if set(found)!=set(wanted):raise ValueError('Missing pricing SKU')
    quote={'observed_unix':time.time(),'source':'Authenticated Cloud Billing Catalog API','components':found,'hourly_usd':sum(x['hourly_component'] for x in found.values()),'billing_verified':False}
    (evidence/'fresh_price_check.json').write_text(json.dumps(quote,indent=2))
    page=api('https://storage.googleapis.com/storage/v1/b/'+BUCKET+'/o?'+urllib.parse.urlencode({'prefix':CHECKPOINT,'maxResults':1000}))
    allowed={'config.json','generation_config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','chat_template.jinja','vocab.json','merges.txt','model.safetensors.index.json','preprocessor_config.json','processor_config.json','video_preprocessor_config.json'}
    objects=[b for b in page.get('items',[]) if '/' not in b['name'][len(CHECKPOINT):] and (b['name'][len(CHECKPOINT):] in allowed or (b['name'][len(CHECKPOINT):].startswith('model-') and b['name'].endswith('.safetensors')))]
    manifest=[{'name':b['name'],'generation':str(b['generation']),'size':int(b['size']),'crc32c':b['crc32c']} for b in sorted(objects,key=lambda x:x['name'])]
    digest=hashlib.sha256(json.dumps(manifest,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    record={'manifest':manifest,'sha256':digest,'matches':digest==EXPECTED}
    (evidence/'checkpoint_preflight.json').write_text(json.dumps(record,indent=2))
    if digest!=EXPECTED:raise ValueError('Checkpoint changed')
    return {'hourly_usd':quote['hourly_usd'],'checkpoint_matches':True,'cloud_resources_created':False}


def worker(prefix,runtime_seconds=5400):
    deadline_seconds=runtime_seconds-300
    from google.cloud import storage
    client=storage.Client();bucket=client.bucket(BUCKET)
    def upload(key,value):bucket.blob(prefix+'/'+key).upload_from_string(json.dumps(value),content_type='application/json')
    started=time.time();proc=None
    try:
        upload('status.json',{'state':'downloading','started_unix':started,'expires_unix':started+deadline_seconds})
        allowed={'config.json','generation_config.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','chat_template.jinja','vocab.json','merges.txt','model.safetensors.index.json','preprocessor_config.json','processor_config.json','video_preprocessor_config.json'}
        blobs=[b for b in client.list_blobs(BUCKET,prefix=CHECKPOINT) if '/' not in b.name[len(CHECKPOINT):] and (b.name[len(CHECKPOINT):] in allowed or (b.name[len(CHECKPOINT):].startswith('model-') and b.name.endswith('.safetensors')))]
        blobs.sort(key=lambda b:b.name)
        manifest=[{'name':b.name,'generation':str(b.generation),'size':int(b.size),'crc32c':b.crc32c} for b in blobs]
        assert hashlib.sha256(json.dumps(manifest,sort_keys=True,ensure_ascii=False).encode()).hexdigest()==EXPECTED,'Checkpoint manifest changed'
        model=Path('/tmp/tuned');model.mkdir()
        for b in blobs:b.download_to_filename(str(model/b.name[len(CHECKPOINT):]),if_generation_match=int(b.generation),checksum='crc32c',timeout=300)
        upload('status.json',{'state':'loading','started_unix':started,'expires_unix':started+deadline_seconds,'checkpoint_sha256':EXPECTED})
        cmd=[sys.executable,'-m','vllm.entrypoints.openai.api_server','--host','127.0.0.1','--port','8000','--model',str(model),'--served-model-name','flipper-tuned','--dtype','bfloat16','--max-model-len','32768','--max-num-seqs','1','--gpu-memory-utilization','0.85','--enforce-eager','--generation-config','auto','--enable-auto-tool-choice','--tool-call-parser','qwen3_coder','--limit-mm-per-prompt','{"image":0,"video":0}']
        log=Path('/tmp/vllm.log').open('w')
        proc=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        def stopped():return bucket.blob(prefix+'/stop.json').exists()
        while time.time()-started<deadline_seconds:
            if proc.poll() is not None:raise RuntimeError('vLLM exited before ready')
            if stopped():return
            try:
                with urllib.request.urlopen('http://127.0.0.1:8000/health',timeout=3) as r:
                    if r.status==200:break
            except (OSError,urllib.error.URLError):time.sleep(3)
        else:raise TimeoutError('Startup deadline')
        upload('status.json',{'state':'ready','started_unix':started,'expires_unix':started+deadline_seconds,'ready_unix':time.time(),'checkpoint_sha256':EXPECTED,'command':cmd})
        seen=set();last_activity=time.time()
        while time.time()-started<deadline_seconds and len(seen)<180:
            if stopped() or time.time()-last_activity>300:break
            for blob in client.list_blobs(BUCKET,prefix=prefix+'/requests/'):
                rid=Path(blob.name).stem
                if rid in seen:continue
                seen.add(rid);request=json.loads(blob.download_as_bytes());t=time.time()
                try:
                    if t-request['created_unix']>300:raise TimeoutError('Expired queued request')
                    payload=request['body']
                    if payload.get('model')!='flipper-tuned' or payload.get('stream'):raise ValueError('Unsupported request')
                    if not 1<=payload.get('max_tokens',0)<=4096:raise ValueError('Output budget outside 1..4096')
                    req=urllib.request.Request('http://127.0.0.1:8000/v1/chat/completions',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
                    with urllib.request.urlopen(req,timeout=min(600,max(1,deadline_seconds-(time.time()-started)))) as r:result={'status':r.status,'body':json.load(r)}
                except urllib.error.HTTPError as e:result={'status':e.code,'body':{'error':e.read(8000).decode(errors='replace')}}
                except Exception as e:result={'status':500,'body':{'error':type(e).__name__+': '+str(e)}}
                result['elapsed_seconds']=time.time()-t
                upload('responses/'+rid+'.json',result)
                last_activity=time.time()
            time.sleep(.5)
    except Exception as e:
        upload('failure.json',{'error':type(e).__name__,'detail':str(e)})
        raise
    finally:
        if proc is not None and proc.poll() is None:
            os.killpg(proc.pid,signal.SIGTERM)
            try:proc.wait(timeout=15)
            except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL)
        if Path('/tmp/vllm.log').exists():bucket.blob(prefix+'/vllm.log').upload_from_filename('/tmp/vllm.log')
        upload('stopped.json',{'stopped_unix':time.time(),'elapsed_seconds':time.time()-started})


def gateway(prefix,port,evidence):
    def health():
        stopped=get(prefix+'/stopped.json')
        if stopped:return {'state':'stopped',**stopped}
        failure=get(prefix+'/failure.json')
        if failure:return {'state':'failed',**failure}
        status=get(prefix+'/status.json') or {'state':'pending'}
        if status.get('expires_unix',float('inf'))<=time.time():return {'state':'expired'}
        return status
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,value):
            data=json.dumps(value).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        def do_GET(self):
            if self.path!='/health':return self.reply(404,{})
            return self.reply(200,health())
        def do_POST(self):
            if self.path!='/v1/chat/completions':return self.reply(404,{})
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=1000000:return self.reply(413,{'error':'request too large'})
            rid=self.headers.get('X-Request-ID') or uuid.uuid4().hex;t=time.time()
            if not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',rid):return self.reply(400,{'error':'Invalid request ID'})
            try:
                body=json.loads(self.rfile.read(length))
                existing=get(prefix+'/requests/'+rid+'.json')
                if existing and existing['body']!=body:return self.reply(409,{'error':'Request ID payload mismatch'})
                result=get(prefix+'/responses/'+rid+'.json') if existing else None
                if result is not None:
                    (evidence/(rid+'.json')).write_text(json.dumps({'request':existing,'response':result,'gateway_elapsed_seconds':time.time()-t,'recovered':True},indent=2))
                    return self.reply(result['status'],result['body'])
                if existing:
                    request=existing
                else:
                    state=health()
                    if state.get('state')!='ready':return self.reply(503,{'error':'Cloud worker not ready','worker':state})
                    request={'created_unix':time.time(),'body':body}
                    try:
                        put(prefix+'/requests/'+rid+'.json',request)
                    except urllib.error.HTTPError:
                        if get(prefix+'/requests/'+rid+'.json') != request:raise
                    (evidence/(rid+'.pending.json')).write_text(json.dumps(request,indent=2))
                while time.time()-t<630:
                    result=get(prefix+'/responses/'+rid+'.json')
                    if result is not None:
                        (evidence/(rid+'.json')).write_text(json.dumps({'request':request,'response':result,'gateway_elapsed_seconds':time.time()-t},indent=2))
                        return self.reply(result['status'],result['body'])
                    time.sleep(.8)
                return self.reply(504,{'error':'Cloud worker response timeout','request_id':rid})
            except Exception as e:
                error={'request_id':rid,'error':type(e).__name__,'elapsed_seconds':time.time()-t}
                if isinstance(e,urllib.error.HTTPError):error.update(upstream_status=e.code,detail=e.read(2000).decode(errors='replace'))
                (evidence/(rid+'.error.json')).write_text(json.dumps(error,indent=2))
                return self.reply(502,error)
        def log_message(self,format,*args):print(format%args,flush=True)
    evidence.mkdir(parents=True,exist_ok=True)
    ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()


def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['worker','preflight','submit','gateway','status','stop','watchdog']);p.add_argument('--prefix',required=True);p.add_argument('--evidence',type=Path,default=Path('.'));p.add_argument('--port',type=int,default=8766);p.add_argument('--runtime-seconds',type=int,default=5400);p.add_argument('--compute-cap-usd',type=float,default=20);p.add_argument('--prior-spend-usd',type=float,default=8.41);a=p.parse_args();a.evidence.mkdir(parents=True,exist_ok=True)
    receipt=a.evidence/'submission.json'
    if not 600<=a.runtime_seconds<=5400:raise ValueError('Runtime must be 600..5400 seconds')
    if a.mode=='preflight':print(json.dumps(preflight(a.evidence)));return
    if a.mode=='worker':return worker(a.prefix,a.runtime_seconds)
    if a.mode=='gateway':return gateway(a.prefix,a.port,a.evidence/'requests')
    if a.mode=='submit':
        if receipt.exists() or (a.evidence/'submit_intent.json').exists():raise ValueError('Submission already attempted; reconcile instead of retrying')
        # Read-only current price and checkpoint checks must be supplied before spending.
        quote=json.loads((a.evidence/'fresh_price_check.json').read_text())
        if time.time()-quote['observed_unix']>3600 or quote['hourly_usd']*a.runtime_seconds/3600+a.prior_spend_usd>a.compute_cap_usd-0.5 or not 0<=a.prior_spend_usd<a.compute_cap_usd or not 1<=a.compute_cap_usd<=20:raise ValueError('Budget or quote age gate failed')
        checkpoint=json.loads((a.evidence/'checkpoint_preflight.json').read_text())
        if checkpoint.get('sha256')!=EXPECTED or not checkpoint.get('matches'):raise ValueError('Checkpoint preflight required')
        existing=api('https://storage.googleapis.com/storage/v1/b/'+BUCKET+'/o?'+urllib.parse.urlencode({'prefix':a.prefix.rstrip('/')+'/', 'maxResults':1}))
        if existing.get('items'):raise ValueError('Remote prefix already used; preserve evidence and choose a new prefix')
        code=base64.b64encode(Path(__file__).read_bytes()).decode()
        bootstrap="import base64,pathlib,subprocess,sys,time; p=pathlib.Path('/tmp/service.py'); p.write_bytes(base64.b64decode('"+code+"')); subprocess.run([sys.executable,str(p),'worker','--prefix',sys.argv[1],'--runtime-seconds',sys.argv[2]],check=True,timeout=max(1,min(int(sys.argv[2])-100,float(sys.argv[3])-time.time())))"
        spec={'displayName':'flipper-workflow-e2e-20261103','labels':{'experiment':'workflow-e2e-20261103'},'jobSpec':{'workerPoolSpecs':[{'replicaCount':'1','machineSpec':{'machineType':'a2-ultragpu-1g','acceleratorType':'NVIDIA_A100_80GB','acceleratorCount':1},'diskSpec':{'bootDiskType':'pd-ssd','bootDiskSizeGb':200},'containerSpec':{'imageUri':IMAGE,'command':['python'],'args':['-c',bootstrap,a.prefix,str(a.runtime_seconds),str(time.time()+a.runtime_seconds-60)]}}],'scheduling':{'timeout':str(a.runtime_seconds)+'s','restartJobOnWorkerRestart':False,'disableRetries':True}}}
        (a.evidence/'job_spec.json').write_text(json.dumps(spec,indent=2))
        intent={'submitted_unix':time.time(),'prefix':a.prefix,'hourly_usd':quote['hourly_usd'],'max_running_seconds':a.runtime_seconds,'prior_compute_estimate_usd':a.prior_spend_usd,'compute_cap_usd':a.compute_cap_usd}
        (a.evidence/'submit_intent.json').write_text(json.dumps(intent,indent=2))
        result=api(f'https://{REGION}-aiplatform.googleapis.com/v1/projects/{PROJECT}/locations/{REGION}/customJobs','POST',spec)
        receipt.write_text(json.dumps(result,indent=2));print(json.dumps({'job_name':result['name'],'state':result['state']}));return
    if a.mode=='stop':
        if get(a.prefix+'/stop.json') is None:put(a.prefix+'/stop.json',{'requested_unix':time.time()})
    job=json.loads(receipt.read_text());url=f'https://{REGION}-aiplatform.googleapis.com/v1/'+job['name']
    if a.mode in ('status','stop'):
        state=api(url);(a.evidence/'job_latest.json').write_text(json.dumps(state,indent=2));print(json.dumps({'job_name':state['name'],'state':state['state'],'worker':get(a.prefix+'/status.json'),'failure':get(a.prefix+'/failure.json'),'stopped':get(a.prefix+'/stopped.json')}));return
    intent=json.loads((a.evidence/'submit_intent.json').read_text())
    while True:
        try:
            state=api(url);(a.evidence/'job_latest.json').write_text(json.dumps(state,indent=2))
            if state['state'] in ('JOB_STATE_SUCCEEDED','JOB_STATE_FAILED','JOB_STATE_CANCELLED','JOB_STATE_EXPIRED'):break
            if time.time()-intent['submitted_unix']>=intent['max_running_seconds']-30:
                api(url+':cancel','POST',{});print('Deadline cancellation requested',flush=True)
        except Exception as e:print(type(e).__name__,flush=True)
        time.sleep(30)
if __name__=='__main__':main()
