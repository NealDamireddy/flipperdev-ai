"""Loopback-only browser interface. No cloud resources start automatically."""
import argparse
import fcntl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import hashlib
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
from .state import DEFAULT_STATE, ROOT, alive, identifier, read, save

from flipperdev.verification.build_profiles import configured_target, require_artifact_profile

STATIC=Path(__file__).parent/'static'
LOCK=threading.Lock()

def launch(module, directory):
    with (directory/'process.log').open('a') as log:
        pid=subprocess.Popen([sys.executable,'-m',module,str(directory)],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,start_new_session=True).pid
        save(directory/'worker_pid.json',{'pid':pid})
        return pid

def snapshot(root):
    runs=[]
    for path in sorted((root/'runs').glob('*/config.json'), key=lambda p:p.stat().st_mtime, reverse=True):
        config=read(path);status=read(path.parent/'status.json',{'state':'starting'})
        if status['state']=='starting':status.update(read(path.parent/'worker_pid.json',{}))
        if status['state'] in ('running','starting') and not alive(status.get('pid')): status['state']='interrupted'
        runs.append({**config,**status})
    cloud=read(root/'cloud.json',{})
    if cloud:
        directory=root/'sessions'/identifier(cloud['id']);cloud.update(read(directory/'status.json',{'state':'starting'}))
        if cloud['state']=='starting':cloud.update(read(directory/'worker_pid.json',{}))
        if cloud['state'] not in ('stopped','error') and not alive(cloud.get('pid')): cloud['state']='needs reconciliation'
    return {'runs':runs,'cloud':cloud}

def make_handler(root, token):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, code, body, content='application/json'):
            payload=json.dumps(body).encode() if content=='application/json' else body
            self.send_response(code);self.send_header('Content-Type',content);self.send_header('Content-Length',str(len(payload)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'")
            self.end_headers();self.wfile.write(payload)
        def valid_host(self): return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
        def do_GET(self):
            if not self.valid_host(): return self.respond(403,{'error':'Loopback host required'})
            parsed=urlparse(self.path);path=parsed.path
            try:
                if path=='/api/state': return self.respond(200,{**snapshot(root),'token':token})
                if path=='/api/run':
                    run=identifier(parse_qs(parsed.query)['id'][0]);directory=root/'runs'/run
                    files={str(p.relative_to(directory/'workspace')):p.read_text(errors='replace')[:100000] for p in (directory/'workspace').rglob('*') if p.is_file() and not p.is_symlink() and p.suffix in ('.c','.h','.fam')}
                    events=(directory/'events.jsonl').read_text()[-60000:] if (directory/'events.jsonl').exists() else ''
                    artifacts=[str(p.relative_to(directory)) for p in (directory/'workspace').rglob('*.fap') if not p.is_symlink()]
                    return self.respond(200,{'files':files,'events':events,'result':read(directory/'result.json'),'plan':read(directory/'plan.json'),'logs':{p.name:p.read_text(errors='replace')[-12000:] for p in (directory/'evidence/logs').glob('*.txt')},'artifacts':artifacts})
                if path=='/api/download':
                    query=parse_qs(parsed.query);directory=root/'runs'/identifier(query['id'][0]);target=(directory/query['path'][0]).resolve()
                    if not target.is_relative_to((directory/'workspace').resolve()) or target.suffix!='.fap': raise ValueError('Invalid artifact')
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
                        if state['cloud'].get('state')!='ready': raise ValueError('Start a cloud session and wait for Ready first')
                        if any(r['state'] in ('running','starting') for r in state['runs']): raise ValueError('A run is already active')
                        prompt=str(data['prompt']).strip();title=str(data.get('title') or prompt[:60]).strip()[:80]
                        if not prompt or len(prompt)>16000: raise ValueError('Prompt must contain 1–16000 characters')
                        profile=data.get('profile','custom')
                        if profile not in ('custom','gauge'): raise ValueError('Unknown profile')
                        build_target=None if data.get('parent') else configured_target(data.get('build_profile','momentum'))
                        run=uuid.uuid4().hex;directory=root/'runs'/run;directory.mkdir(parents=True)
                        parent=data.get('parent')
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
                            for file in old.rglob('*'):
                                if file.is_file() and not file.is_symlink() and file.suffix in ('.c','.h','.fam'):
                                    target=directory/'workspace'/file.relative_to(old);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(file,target)
                        config={'id':run,'title':title,'prompt':prompt,'profile':profile,'frontier':bool(data.get('frontier',True)),'parent':parent,'created':time.time(),'build_target':build_target,'cloud_session_id':state['cloud']['id']}
                        save(directory/'config.json',config);save(directory/'status.json',{'state':'starting','pid':os.getpid()});launch('flipperdev.studio.worker',directory)
                    elif self.path=='/api/run/stop': (root/'runs'/identifier(data['id'])/'cancel').touch()
                    else: raise ValueError('Unknown action')
                self.respond(200,{'ok':True})
            except Exception as exc: self.respond(400,{'error':str(exc)})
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
