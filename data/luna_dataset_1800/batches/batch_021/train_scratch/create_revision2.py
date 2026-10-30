import hashlib, json
from pathlib import Path
ROOT=Path('data/luna_dataset_1800')
B=ROOT/'batches'
OUT=B/'batch_021'
SESSION='01a1894c-a0f5-72f0-a65a-ce26afdba55a'
def load_row(path,cid):
    for line in Path(path).read_text().splitlines():
        row=json.loads(line)
        if row.get('candidate_id')==cid or row.get('seed',{}).get('candidate_id')==cid:
            return row
    raise KeyError((path,cid))
def sha(s): return hashlib.sha256(s.encode()).hexdigest()
def row_for(parent_release, bad_file, parent_id, new_id, title, prompt, issue, fixed_rationale, assertion, host_bad, host_good, transform):
    parent=load_row(parent_release,parent_id)
    allowed={'candidate_id','bucket','task_category','task_family','origin_type','source_repo','repo_key','source_paths','git_commit','git_blob_shas','sha256_hashes','license','pin_version','developer_prompt','architectural_explanation','exact_answer_files','initial_broken_files'}
    seed={k:v for k,v in parent.items() if k in allowed}
    seed['candidate_id']=new_id
    initial={k:v for k,v in load_row(bad_file,parent_id)['seed']['exact_answer_files'].items()}
    seed['developer_prompt']=prompt+'\n\n### Broken `application.fam`\n```python\n'+initial['application.fam']+'```\n\n### Broken C source `'+next(k for k in initial if k.endswith('.c'))+'`\n```c\n'+initial[next(k for k in initial if k.endswith('.c'))]+'```'
    seed['architectural_explanation']=fixed_rationale
    seed['exact_answer_files']=dict(parent['exact_answer_files'])
    seed['initial_broken_files']={}
    # The earlier accepted answer's exact complete app is the behavior-broken input.
    out={
      'seed':seed,
      'split':'train',
      'generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':SESSION},
      'scenario':title,
      'task_kind':'behavior_error_repair',
      'behavior_initial_files':initial,
      'parent_candidate_id':parent_id,
      'transformation_description':transform,
    }
    return out, parent, initial

# Use exact current accepted release answers as the correction targets.
str_prompt='''Repair the observed runtime behavior in the complete app below. Keep its stated result `ABQ-Z` and its assertion; do not weaken or remove the expected-result check. The pinned FuriString positional replacement removes the requested number of bytes beginning at the offset, then inserts the replacement. Change the API usage so the existing input produces the stated result, and return the complete corrected `application.fam` and C source.\n\nObserved host assertion failure: `Assertion failed: (furi_string_equal_str(code, "ABQ-Z"))`. The code compiled successfully before failing at runtime.'''
args_prompt=("Repair the observed runtime behavior in the complete app below. Preserve the intended contract: parse the quoted path `/ext/daily logs/run.csv`, verify its `.csv` extension, convert the remaining `250ms` token to 250 milliseconds, and ensure the original argument string is fully consumed. Do not remove or weaken these checks. In the pinned SDK, `args_read_duration` converts a duration from a string but does not consume that input; use the exported argument helpers to consume the token before conversion, then return the complete corrected `application.fam` and C source.\n\nObserved host assertion failure: `Assertion failed: (delay_ms == 250U && furi_string_empty(args))`. The code compiled successfully before failing at runtime.")
rows=[]; evidence=[]
specs=[
 ('data/luna_dataset_1800/batches/batch_004/run/release/train.jsonl','data/luna_dataset_1800/batches/batch_004/train_candidates.jsonl','b004_train_str_04','b021_train_repair_b004_train_str_04', 'FuriString positional replacement span repair',str_prompt,'Replace count 3 removed only three bytes, producing ABQ3-Z rather than ABQ-Z.','Use a four-byte removal span beginning at offset two so the hyphen plus three digits are replaced by Q; preserve the expected ABQ-Z assertion.','Assertion failed: (furi_string_equal_str(code, "ABQ-Z"))','data/luna_dataset_1800/host_oracle_trial/export_curated_017_r3_expanded_retry2/report.json','data/luna_dataset_1800/host_oracle_trial/corrected_runtime/b004_train_str_04_r2/report.json','replace span length corrected from 3 to 4'),
 ('data/luna_dataset_1800/batches/batch_005/revision3/run/release/train.jsonl','data/luna_dataset_1800/batches/batch_005/train_candidates_revision2.jsonl','b005_train_args_01','b021_train_repair_b005_train_args_01','Argument duration consumption behavior repair',args_prompt,'args_read_duration parses but does not consume the argument string, so the empty-input postcondition fails.','Consume the duration text into a separate FuriString with args_read_string_and_trim, verify args is empty, then convert that token with args_read_duration; preserve 250 ms and all path checks.','Assertion failed: (delay_ms == 250U && furi_string_empty(args))','data/luna_dataset_1800/host_oracle_trial/export_curated_017_r3_expanded_retry2/report.json','data/luna_dataset_1800/host_oracle_trial/corrected_runtime/b005_train_args_01_r3/report.json','explicitly consume remaining token before non-mutating duration conversion'),
]
for release,badpath,pid,nid,title,prompt,issue,rationale,assertion,badreport,goodreport,transform in specs:
    row,parent,initial=row_for(release,badpath,pid,nid,title,prompt,issue,rationale,assertion,None,None,transform)
    rows.append(row)
    audit=json.loads(Path('data/luna_dataset_1800/actual_host_runtime_audit_v1.json').read_text())
    host_bad=next(e for e in audit['entries'] if e['candidate_id']==pid)
    evidence.append({'candidate_id':nid,'parent_candidate_id':pid,'task_kind':row['task_kind'],'split':'train','task_family':row['seed']['task_family'],'source_paths':row['seed']['source_paths'],'source_git_blob_shas':row['seed']['git_blob_shas'],'source_sha256_hashes':row['seed']['sha256_hashes'],'license':row['seed']['license'],'generator':row['generator'],'parent_release_file':release,'parent_answer_sha256':parent['answer_sha256'],'parent_exact_answer_files_sha256':sha(json.dumps(parent['exact_answer_files'],sort_keys=True,separators=(',',':'))),'broken_input_sha256':sha(json.dumps(initial,sort_keys=True,separators=(',',':'))),'broken_answer_files_sha256':sha(json.dumps(initial,sort_keys=True,separators=(',',':'))),'broken_file_sha256':{k:sha(v) for k,v in initial.items()},'correct_answer_sha256':sha(json.dumps(row['seed']['exact_answer_files'],sort_keys=True,separators=(',',':'))),'correct_file_sha256':{k:sha(v) for k,v in row['seed']['exact_answer_files'].items()},'runtime_audit_report':badreport,'runtime_audit_report_sha256':hashlib.sha256(Path(badreport).read_bytes()).hexdigest(),'prior_failed_host_result':{'failed_answer_sha256':host_bad['answer_sha256'],'failed_answer_c_sha256':host_bad['c_answer_sha256'],'host_status':host_bad['host_status'],'host_stderr':host_bad['host_stderr'],'source_binding':host_bad['source_binding'],'prior_review_evidence_path':host_bad['prior_review_evidence_path'],'prior_review_evidence_sha256':host_bad['prior_review_evidence_sha256']},'corrected_host_report':goodreport,'corrected_host_report_sha256':hashlib.sha256(Path(goodreport).read_bytes()).hexdigest(),'corrected_host_status':json.loads(Path(goodreport).read_text())['status_counts'],'assertion':assertion,'diagnosis':issue,'transformation':transform})

out=OUT/'train_candidates_revision2.jsonl'
out.write_text(''.join(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows))
report={'title':'Batch 021 TRAIN behavior-repair authoring report','author_task':'/root/luna_production_train','generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':SESSION},'generated_count':len(rows),'task_kind':'behavior_error_repair','all_inputs_compile_before_repair':True,'no_sdk_build_performed':True,'runtime_evidence_note':'Each original behavior failure is taken from actual_host_runtime_audit_v1.json and corrected-answer pass reports from actual pinned-library host runs. No failure was fabricated or introduced by editing. Corrected source files are byte-for-byte identical to the accepted parent release exact_answer_files.','entries':evidence}
(OUT/'train_generation_revision2.md').write_text('# Batch 021 TRAIN behavior repairs\n\nTwo targeted repairs reuse accepted source-grounded applications whose exact accepted answers had independent pinned-library host runtime assertion failures. Each task presents the complete pre-fix app, the actual concise assertion diagnostic, and the behavior contract. The correction answer files exactly match the currently accepted parent release answers; the dataset rows are behavior-error repairs, not compiler repairs.\n\nNo firmware source, accepted release, or prior candidate was modified. No SDK build was run. Native generator runtime identity is the observed CODEX_THREAD_ID `'+SESSION+'`.\n\n'+''.join(f"- `{x['candidate_id']}` repairs `{x['parent_candidate_id']}`: {x['diagnosis']} Actual corrected host status: `{x['corrected_host_status']}`.\n" for x in evidence)+'\nDetailed byte hashes and report paths are in `train_scratch/evidence.json`.\n')
(OUT/'train_scratch/revision2_evidence.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
# Preflight task contracts and exact parent answer equality.
for row,spec in zip(rows,specs):
    release,badpath,pid,*_=spec
    parent=load_row(release,pid)
    assert set(row['seed'])=={'candidate_id','bucket','task_category','task_family','origin_type','source_repo','repo_key','source_paths','git_commit','git_blob_shas','sha256_hashes','license','pin_version','developer_prompt','architectural_explanation','exact_answer_files','initial_broken_files'}
    assert row['task_kind']=='behavior_error_repair' and row['seed']['task_category']=='furi_hal_api_usage'
    assert row['behavior_initial_files'].keys()=={'application.fam',next(k for k in row['behavior_initial_files'] if k.endswith('.c'))}
    assert row['seed']['exact_answer_files']==parent['exact_answer_files']
    assert row['parent_candidate_id']==pid and row['generator']['session_id']==SESSION
print(out, 'rows=',len(rows), 'sha256=',hashlib.sha256(out.read_bytes()).hexdigest())
