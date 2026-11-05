"""Apply independent accepted receipts, resume frozen runs, then publish as one selection."""
import hashlib,json,sys,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'tools'))
import luna_batch_queue as queue
import audit_luna_selected_evidence as audit
DATA=ROOT/'data/luna_dataset_1800'
def read(p): return json.loads(p.read_text())
def canon(v): return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def main():
 stages=read(BASE/'stages.json');approval=read(BASE/'lead_acceptance.json')
 assert approval['decision']=='accept_verified_repairs'
 receipts=[json.loads(l) for l in (BASE/'verification/reviews.jsonl').read_text().splitlines()]
 byid={r['candidate_id']:r for r in receipts};expected={cid for s in stages for cid in s['changed_ids']}
 assert set(byid)==expected and len(receipts)==40
 assert all(r['verdict']=='accepted' and r['reviewer']=='01a18ba5-6044-75e2-8e60-36fbe442b32e' for r in receipts)
 before=(DATA/'progress.json').read_bytes();progress=json.loads(before)
 # Never overwrite another chat's newer revision of an affected batch.
 for s in stages:
  assert s['previous_release'] in progress['current_selected_releases'],f"Concurrent replacement: {s['batch']}"
  old=DATA/s['previous_release']/'manifest.json';assert hashlib.sha256(old.read_bytes()).hexdigest()==s['previous_manifest_sha256']
 releases=[];logs=[]
 for s in stages:
  workspace=ROOT/s['workspace'];reviewpath=workspace/'reviews.jsonl';existing=[json.loads(l) for l in reviewpath.read_text().splitlines() if l.strip()];existing_byid={r['candidate_id']:r for r in existing}
  for cid in s['changed_ids']:
   r=dict(byid[cid]);src=(BASE/'verification'/r['evidence_path']).resolve();assert src.is_relative_to(BASE.resolve())
   raw=src.read_bytes();assert hashlib.sha256(raw).hexdigest()==r['evidence_sha256']
   dest=workspace/'review/repair_evidence'/f'{cid}.json';dest.parent.mkdir(parents=True,exist_ok=True)
   if dest.exists():assert dest.read_bytes()==raw
   else:dest.write_bytes(raw)
   r['evidence_path']=str(dest.relative_to(workspace));existing_byid[cid]=r
  reviewpath.write_bytes(b''.join(canon(r)+b'\n' for _,r in sorted(existing_byid.items())))
  proc=subprocess.run([str(ROOT/'.venv/bin/python'),'-m','flipperdev.data_pipeline.dataset_pipeline','--config',str(ROOT/s['config']),'--run-dir',str(ROOT/s['run'])],cwd=ROOT,env=__import__('os').environ|{'PYTHONPATH':str(ROOT/'src')},capture_output=True,text=True)
  logs.append({'batch':s['batch'],'returncode':proc.returncode,'stdout':proc.stdout,'stderr':proc.stderr});(BASE/'resume_logs.json').write_text(json.dumps(logs,indent=2)+'\n')
  assert proc.returncode==0,proc.stderr+proc.stdout
  release=ROOT/s['run']/'release';assert release.is_dir()
  accepted={json.loads(l)['candidate_id'] for split in ['train','validation','test'] for l in (release/f'{split}.jsonl').read_text().splitlines()}
  assert set(s['changed_ids'])<=accepted
  releases.append(release)
 # Recheck affected selection immediately before the queue's optimistic atomic publish.
 current=read(DATA/'progress.json')
 assert all(s['previous_release'] in current['current_selected_releases'] for s in stages)
 (BASE/'progress_prepublication.json').write_text(json.dumps(current,indent=2)+'\n')
 active_before=(DATA/'progress.json').read_bytes()
 candidate_progress=DATA/'progress_audit_repair_candidate.json'
 candidate_progress.write_bytes(active_before)
 result=queue.publish(releases,progress_path=candidate_progress)
 (BASE/'publication.json').write_text(json.dumps(result,indent=2)+'\n')
 integrity=audit.audit_selected(candidate_progress);(BASE/'final_integrity.json').write_text(json.dumps(integrity,indent=2)+'\n');assert integrity['status']=='passed'
 assert (DATA/'progress.json').read_bytes()==active_before,'Concurrent progress update: rebase before selecting export'
 __import__('os').replace(candidate_progress,DATA/'progress.json')
 print(json.dumps({'publication':result,'integrity':integrity},indent=2))
if __name__=='__main__':main()
