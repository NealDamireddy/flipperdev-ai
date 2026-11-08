"""Loopback-only browser interface. No cloud resources start automatically."""
import argparse
import fcntl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import hashlib
import io
import mimetypes
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import threading
import time
from urllib.parse import urlparse, parse_qs
import uuid
import webbrowser
import zipfile
from .state import DEFAULT_STATE, ROOT, alive, identifier, read, save
from .inference import configured_inference, check_ready

from flipperdev.verification.build_profiles import configured_target, require_artifact_profile

STATIC=Path(__file__).parent/'static'
LOCK=threading.Lock()

def execution_status(directory):
    status=read(directory/'status.json',{'state':'starting'})
    if status['state'] in ('running','starting'):
        status.update(read(directory/'worker_pid.json',{}))
        if not alive(status.get('pid')):status={**status,'state':'interrupted','error':'Worker exited; retained files and evidence remain available'}
    return status

def run_report(directory):
    """Describe evidence without upgrading a build or partial test to success."""
    from .verification import verification_status
    config=read(directory/'config.json',{})
    status=execution_status(directory)
    verification=verification_status(directory)
    result=read(directory/'latest-result.json') or read(directory/'result.json')
    artifacts=read(directory/'artifacts.json',[])
    files=source_files(directory)
    compiled=bool(status.get('verified_success'))
    tested=bool(verification and (verification.get('hardware_test') in ('PASS','FAIL') or verification.get('state')=='HARDWARE_PASS'))
    complete=bool(compiled and tested and verification and verification.get('overall_pass') is True
                  and verification.get('hardware_acceptance')=='PASS'
                  and verification.get('artifact_sha256') in {a.get('sha256') for a in artifacts}
                  and verification.get('full_request_verification') in ('VERIFIED','PASS'))
    hardware_state=(verification or {}).get('state')
    stopped=hardware_state=='CANCELLED' or status.get('state') in ('cancelled','canceled') or (status.get('state')=='stopped' and (directory/'cancel').exists())
    needs_operator=hardware_state=='NEEDS_OPERATOR'
    failed=status.get('state') in ('error','failed','interrupted') or (status.get('state')=='stopped' and not stopped) or hardware_state in ('FAIL','ERROR','INTERRUPTED','BUDGET_EXHAUSTED')
    complete=complete and not (failed or stopped or needs_operator)
    label=('Failed' if failed else 'Stopped' if stopped else 'Needs operator' if needs_operator else 'Functionally verified' if complete else 'Partially verified' if verification and verification.get('overall_pass') else 'Hardware tested' if tested else 'Compilation verified' if compiled else 'Generated' if files else 'Pending')
    return {'version':1,'id':config.get('id'),'requirements':config.get('prompt'),'execution':status,
        'verification_level':label,'generated':bool(files),'compilation_verified':compiled,
        'hardware_tested':tested,'functionally_verified':complete,'verification':verification,
        'artifacts':artifacts,'result':result,'repair':read(directory/'verification/repair-report.json'),
        'limitations':([] if complete else ['Full request compliance has not been established.'])}

def source_files(directory):
    workspace=source_workspace(directory)
    return {str(p.relative_to(workspace)):p for p in workspace.rglob('*')
            if p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(workspace)
            and p.suffix in ('.c','.h','.fam','.png','.txt','.json') and 'dist' not in p.parts}

def source_workspace(directory):
    repair=read(directory/'verification/repair-report.json',{})
    workspace=Path(repair.get('latest_source_directory') or directory/'workspace').resolve()
    if not workspace.is_relative_to(directory.resolve()):raise ValueError('Source revision is outside this run')
    return workspace

def compiler_logs(directory):
    """Keep original diagnostics and identify logs belonging to a repaired revision."""
    roots={'original':directory/'evidence/logs'}
    workspace=source_workspace(directory)
    if workspace!=(directory/'workspace').resolve():
        roots['latest repair']=workspace.parent/'evidence/logs'
    return {label+'/'+p.name:p.read_text(errors='replace')[-12000:]
            for label,folder in roots.items() for p in folder.glob('*.txt')
            if not p.is_symlink() and p.resolve().is_relative_to(directory.resolve())}

def launch(module, directory):
    with (directory/'process.log').open('a') as log:
        pid=subprocess.Popen([sys.executable,'-m',module,str(directory)],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,start_new_session=True).pid
        save(directory/'worker_pid.json',{'pid':pid})
        return pid

def snapshot(root):
    runs=[]
    for path in sorted((root/'runs').glob('*/config.json'), key=lambda p:p.stat().st_mtime, reverse=True):
        config=read(path);status=execution_status(path.parent)
        report=run_report(path.parent)
        runs.append({**config,**status,'verification_level':report['verification_level'],'hardware_state':(report['verification'] or {}).get('state')})
    cloud=read(root/'cloud.json',{})
    if cloud:
        directory=root/'sessions'/identifier(cloud['id']);cloud.update(read(directory/'status.json',{'state':'starting'}))
        if cloud['state']=='starting':cloud.update(read(directory/'worker_pid.json',{}))
        if cloud['state'] not in ('stopped','error') and not alive(cloud.get('pid')): cloud['state']='needs reconciliation'
    return {'runs':runs,'cloud':cloud,'inference':configured_inference()}

def make_handler(root, token):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, code, body, content='application/json'):
            payload=json.dumps(body).encode() if content=='application/json' else body
            self.send_response(code);self.send_header('Content-Type',content);self.send_header('Content-Length',str(len(payload)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            try:self.wfile.write(payload)
            except (BrokenPipeError,ConnectionResetError):pass
        def valid_host(self): return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
        def do_GET(self):
            if not self.valid_host(): return self.respond(403,{'error':'Loopback host required'})
            parsed=urlparse(self.path);path=parsed.path
            try:
                if path=='/api/state': return self.respond(200,{**snapshot(root),'token':token})
                if path=='/api/event-stream':
                    query=parse_qs(parsed.query);directory=root/'runs'/identifier(query['id'][0])
                    if not (directory/'config.json').exists():raise ValueError('Run not found')
                    cursor=int(self.headers.get('Last-Event-ID') or query.get('cursor',['0'])[0])
                    if cursor<0:raise ValueError('Invalid event cursor')
                    event_path=directory/'events.jsonl'
                    if cursor>(event_path.stat().st_size if event_path.exists() else 0):raise ValueError('Event cursor exceeds log')
                    self.send_response(200);self.send_header('Content-Type','text/event-stream')
                    self.send_header('Cache-Control','no-store');self.end_headers()
                    deadline=time.monotonic()+15
                    try:
                        while time.monotonic()<deadline:
                            event_path=directory/'events.jsonl'
                            raw=event_path.read_bytes() if event_path.exists() else b''
                            chunk=raw[cursor:cursor+60000];complete=chunk.rfind(b'\n')+1
                            if complete:
                                cursor+=complete
                                payload={'events':[json.loads(line) for line in chunk[:complete].splitlines()]}
                                self.wfile.write(f'id: {cursor}\ndata: {json.dumps(payload)}\n\n'.encode())
                            else:self.wfile.write(b': keepalive\n\n')
                            self.wfile.flush();time.sleep(.5)
                    except (BrokenPipeError,ConnectionResetError):pass
                    return
                if path=='/api/run':
                    from .verification import verification_status
                    run=identifier(parse_qs(parsed.query)['id'][0]);directory=root/'runs'/run
                    files={name:p.read_text(errors='replace')[:100000] for name,p in source_files(directory).items() if p.suffix in ('.c','.h','.fam')}
                    events=(directory/'events.jsonl').read_text()[-60000:] if (directory/'events.jsonl').exists() else ''
                    artifacts=[a['path'] for a in read(directory/'artifacts.json',[])]
                    return self.respond(200,{'files':files,'events':events,'result':read(directory/'latest-result.json') or read(directory/'result.json'),'plan':read(directory/'plan.json'),'logs':compiler_logs(directory),'artifacts':artifacts,'verification_request':read(directory/'verification-request.json'),'verification':verification_status(directory),'report':run_report(directory)})
                if path in ('/api/report','/api/source-archive','/api/events'):
                    query=parse_qs(parsed.query);directory=root/'runs'/identifier(query['id'][0])
                    if not (directory/'config.json').is_file():raise ValueError('Run not found')
                    if path=='/api/report':return self.respond(200,run_report(directory))
                    if path=='/api/events':
                        cursor=int(query.get('cursor',['0'])[0])
                        if cursor<0:raise ValueError('Invalid event cursor')
                        event_path=directory/'events.jsonl'
                        raw=event_path.read_bytes() if event_path.exists() else b''
                        if cursor>len(raw):raise ValueError('Event cursor exceeds log')
                        chunk=raw[cursor:cursor+60000];complete=chunk.rfind(b'\n')+1
                        return self.respond(200,{'cursor':cursor+complete,'events':[json.loads(line) for line in chunk[:complete].splitlines()]})
                    buffer=io.BytesIO()
                    with zipfile.ZipFile(buffer,'w',zipfile.ZIP_DEFLATED) as archive:
                        for name,file in source_files(directory).items():archive.writestr(name,file.read_bytes())
                        archive.writestr('studio-run-report.json',json.dumps(run_report(directory),indent=2))
                    return self.respond(200,buffer.getvalue(),'application/zip')
                if path=='/api/download':
                    query=parse_qs(parsed.query);directory=root/'runs'/identifier(query['id'][0]);target=(directory/query['path'][0]).resolve()
                    if not target.is_relative_to(directory.resolve()) or target.suffix!='.fap': raise ValueError('Invalid artifact')
                    if not read(directory/'status.json',{}).get('verified_success'): raise ValueError('Only verified builds can be downloaded')
                    manifest=read(directory/'artifacts.json',[]);artifact=next((a for a in manifest if (directory/a['path']).resolve()==target),None)
                    expected=artifact['sha256'] if artifact else None
                    payload=target.read_bytes()
                    if not expected or hashlib.sha256(payload).hexdigest()!=expected: raise ValueError('Artifact integrity check failed')
                    config=read(directory/'config.json',{})
                    if config.get('build_target'):
                        if artifact.get('build_target') != config['build_target']: raise ValueError('Artifact build target mismatch')
                        receipt=read(directory/'build_target.json',{})
                        if receipt.get('target') != config['build_target'] or not receipt.get('sdk_identity') or artifact.get('sdk_identity') != receipt['sdk_identity']:
                            raise ValueError('Artifact SDK receipt mismatch')
                        actual=require_artifact_profile(payload,config['build_target']['build_profile'])
                        if artifact.get('target') != actual: raise ValueError('Artifact target metadata mismatch')
                    return self.respond(200,payload,'application/octet-stream')
                assets={'/':'index.html','/app.js':'app.js','/style.css':'style.css'}
                if path not in assets: return self.respond(404,{'error':'Not found'})
                asset=STATIC/assets[path];return self.respond(200,asset.read_bytes(),mimetypes.guess_type(asset)[0] or 'text/plain')
            except (ValueError,KeyError,FileNotFoundError) as exc: self.respond(400,{'error':str(exc)})
        def do_POST(self):
            if not self.valid_host() or self.headers.get('X-Studio-Token')!=token: return self.respond(403,{'error':'Invalid local session token'})
            origin=self.headers.get('Origin')
            if origin and origin not in (f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'): return self.respond(403,{'error':'Invalid origin'})
            created_run=None
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=40000: raise ValueError('Request too large or empty')
                data=json.loads(self.rfile.read(size))
                with LOCK:
                    state=snapshot(root)
                    if self.path=='/api/cloud/start':
                        from .cloud import runtime_for_cap
                        cap=float(data['cap']);runtime_for_cap(cap,6)
                        if state['cloud'].get('state') not in (None,'stopped','error'): raise ValueError('A session is active or requires reconciliation; do not create a duplicate')
                        session=uuid.uuid4().hex;directory=root/'sessions'/session;directory.mkdir(parents=True)
                        config={'id':session,'cap':cap,'prefix':'studio/'+session};save(directory/'config.json',config);save(root/'cloud.json',config)
                        save(directory/'status.json',{'state':'starting','pid':os.getpid(),'cap':cap});launch('flipperdev.studio.cloud',directory)
                    elif self.path=='/api/cloud/stop':
                        session=state['cloud'];directory=root/'sessions'/identifier(session['id']);(directory/'stop').touch()
                        if not alive(session.get('pid')):
                            save(directory/'status.json',{'state':'starting','pid':os.getpid(),'cap':session['cap']});launch('flipperdev.studio.cloud',directory)
                    elif self.path=='/api/cloud/reconnect':
                        session=state['cloud'];directory=root/'sessions'/identifier(session['id'])
                        if alive(session.get('pid')):raise ValueError('Supervisor is already running')
                        save(directory/'status.json',{'state':'starting','pid':os.getpid(),'cap':session['cap']});launch('flipperdev.studio.cloud',directory)
                    elif self.path=='/api/run/start':
                        if any(r['state'] in ('running','starting') for r in state['runs']): raise ValueError('A run is already active')
                        prompt=str(data['prompt']).strip();title=str(data.get('title') or prompt[:60]).strip()[:80]
                        if not prompt or len(prompt)>16000: raise ValueError('Prompt must contain 1–16000 characters')
                        profile=data.get('profile','custom')
                        if profile not in ('custom','gauge'): raise ValueError('Unknown profile')
                        if not isinstance(data.get('frontier',False),bool): raise ValueError('Frontier assistance must be boolean')
                        build_target=None if data.get('parent') else configured_target(data.get('build_profile','momentum'))
                        inference=configured_inference()
                        readiness=check_ready(inference)
                        if not readiness['ready']: raise ValueError(readiness['error'])
                        parent=data.get('parent')
                        old=None
                        if parent:
                            previous=read(root/'runs'/identifier(parent)/'config.json')
                            if not previous: raise ValueError('Previous run missing')
                            prompt=previous['prompt']+'\nFollow-up request: '+prompt
                            if len(prompt)>24000: raise ValueError('Combined project requirements exceed 24000 characters; start a focused project')
                            profile=previous['profile']
                            build_target=previous.get('build_target') or configured_target()
                            if configured_target(build_target['build_profile']) != build_target: raise ValueError('Parent SDK configuration changed')
                            old=root/'runs'/identifier(parent)/'workspace'
                            if not old.is_dir(): raise ValueError('Parent workspace missing')
                        hardware_config=data.get('hardware_verification')
                        baseline_raw=None
                        if hardware_config is not None:
                            from .repair import validate_policy
                            if not isinstance(hardware_config,dict) or hardware_config.get('confirm_hardware') is not True:
                                raise ValueError('Automatic hardware verification requires explicit device authorization')
                            if build_target['build_profile']!='official-1.5.1':raise ValueError('Automatic hardware verification requires Official 1.5.1')
                            baseline_path=Path(str(hardware_config.get('baseline_path','')))
                            if not baseline_path.is_absolute() or not baseline_path.is_file():raise ValueError('Select an absolute trusted baseline path')
                            baseline_raw=baseline_path.read_bytes()
                            if len(baseline_raw)>200000:raise ValueError('Hardware baseline exceeds 200KB')
                            json.loads(baseline_raw)
                            hardware_config={**hardware_config,'repair_policy':validate_policy(hardware_config.get('repair_policy')),'original_baseline_path':str(baseline_path),'baseline_sha256':hashlib.sha256(baseline_raw).hexdigest()}
                        run=uuid.uuid4().hex;directory=root/'runs'/run;directory.mkdir(parents=True)
                        created_run=directory
                        save(directory/'inference_readiness.json',readiness)
                        if old is not None:
                            for file in old.rglob('*'):
                                if file.is_file() and not file.is_symlink() and file.suffix in ('.c','.h','.fam'):
                                    target=directory/'workspace'/file.relative_to(old);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(file,target)
                        config={'id':run,'title':title,'prompt':prompt,'profile':profile,'frontier':data.get('frontier',False),'parent':parent,'created':time.time(),'build_target':build_target,'cloud_session_id':state['cloud'].get('id'),'inference':inference}
                        if hardware_config is not None:
                            frozen=directory/'hardware-baseline.json';frozen.write_bytes(baseline_raw)
                            config['hardware_verification']={**hardware_config,'baseline_path':str(frozen.resolve())}
                        save(directory/'config.json',config);save(directory/'status.json',{'state':'starting','pid':os.getpid()});launch('flipperdev.studio.worker',directory)
                    elif self.path=='/api/run/verification-request':
                        from .verification import prepare_request
                        prepare_request(root/'runs'/identifier(data['id']),data)
                    elif self.path=='/api/run/verification-start':
                        if data.get('confirm_hardware') is not True: raise ValueError('Explicit hardware confirmation is required')
                        from .verification import launch_verification
                        directory=root/'runs'/identifier(data['id'])
                        launch_verification(directory,data)
                        try:
                            pid=launch('flipperdev.studio.verification',directory)
                            save(directory/'verification/worker_pid.json',{'pid':pid})
                        except Exception as exc:
                            save(directory/'verification/status.json',{'state':'ERROR','error':type(exc).__name__})
                            raise
                    elif self.path=='/api/run/stop': (root/'runs'/identifier(data['id'])/'cancel').touch()
                    else: raise ValueError('Unknown action')
                self.respond(200,{'ok':True,**({'id':created_run.name} if created_run is not None else {})})
            except Exception as exc:
                if created_run is not None and not (created_run/'config.json').exists():
                    shutil.rmtree(created_run)
                elif created_run is not None:
                    save(created_run/'status.json',{'state':'error','error':str(exc),'verified_success':False})
                self.respond(400,{'error':str(exc)})
        def log_message(self,*args): pass
    return Handler

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',type=int,default=8787);p.add_argument('--state',type=Path,default=DEFAULT_STATE);p.add_argument('--open',action='store_true');args=p.parse_args()
    args.state.mkdir(parents=True,exist_ok=True)
    lock=(args.state/'server.lock').open('w')
    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: raise SystemExit('Studio is already running for this state directory')
    server=ThreadingHTTPServer(('127.0.0.1',args.port),make_handler(args.state.resolve(),secrets.token_urlsafe(32)))
    url=f'http://127.0.0.1:{server.server_port}';print(url,flush=True)
    if args.open:webbrowser.open(url)
    server.serve_forever()
if __name__=='__main__':main()
