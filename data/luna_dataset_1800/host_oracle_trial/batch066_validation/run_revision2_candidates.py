#!/usr/bin/env python3
import hashlib, json, pathlib, re, subprocess, sys, time
ROOT=pathlib.Path('/Users/nealdamireddy/Documents/ChatGPT/flipper zero')
FW=ROOT/'Momentum-Firmware'; SUPPORT=ROOT/'data/luna_dataset_1800/host_oracle_trial/batch066_validation'
CAND=ROOT/'data/luna_dataset_1800/batches/batch_066/candidates.jsonl'
LIBS={'scale_datetime_calendar_conversion':[FW/'lib/datetime/datetime.c'],'scale_bit_buffer':[FW/'lib/toolbox/bit_buffer.c']}

def sha(b): return hashlib.sha256(b).hexdigest()
def main():
 out=SUPPORT/'run_revision2'
 if out.exists(): raise SystemExit(f'refusing existing directory {out}')
 out.mkdir()
 rows=[json.loads(x) for x in CAND.read_text().splitlines()]
 results=[]
 for r in rows:
  s=r['seed']; cid=s['candidate_id']; fam=next(v for k,v in s['exact_answer_files'].items() if k.endswith('.fam'))
  source=next(v for k,v in s['exact_answer_files'].items() if k.endswith('.c'))
  entry=re.search(r'entry_point="([^"]+)"',fam).group(1)
  app=out/f'{cid}.c'; app.write_text(source)
  wrapper=out/f'{cid}_runner.c'; wrapper.write_text(f'#include <stdint.h>\nint32_t {entry}(void*);\nint main(void) {{ return {entry}(0); }}\n')
  lib=LIBS[s['task_family']]
  cmd=['clang','-std=c11','-Wall','-Wextra','-Werror','-O0','-g','-I'+str(SUPPORT/'include'),'-I'+str(FW),'-I'+str(FW/'lib'),*map(str,[app,wrapper,*lib]),'-o',str(out/cid)]
  t=time.monotonic(); comp=subprocess.run(cmd,capture_output=True,text=True,timeout=60); ct=round(time.monotonic()-t,4)
  ran=None; rt=None
  if comp.returncode==0:
   t=time.monotonic(); ran=subprocess.run([str(out/cid)],capture_output=True,text=True,timeout=10); rt=round(time.monotonic()-t,4)
  results.append({'candidate_id':cid,'family':s['task_family'],'main_c_sha256':sha(source.encode()),'compile_command':cmd,'compile_exit_code':comp.returncode,'compile_stderr':comp.stderr,'compile_seconds':ct,'run_exit_code':ran.returncode if ran else None,'run_stdout':ran.stdout if ran else None,'run_stderr':ran.stderr if ran else None,'run_seconds':rt})
 report={'batch':'066_revision2','candidate_path':str(CAND),'candidate_sha256':sha(CAND.read_bytes()),'compiler':subprocess.run(['clang','--version'],capture_output=True,text=True,check=True).stdout.splitlines()[0],'host':subprocess.run(['uname','-a'],capture_output=True,text=True,check=True).stdout.strip(),'license':{'name':'GPL-3.0','path':'Momentum-Firmware/LICENSE','sha256':sha((FW/'LICENSE').read_bytes())},'source_sha256':{str(p.relative_to(FW)):sha(p.read_bytes()) for ps in LIBS.values() for p in ps},'support_shim_sha256':sha((SUPPORT/'include/furi.h').read_bytes()),'mocked_library_behavior':False,'independent_oracles':['Business-day result independently computed by calendar date arithmetic with the explicit holiday dates.','Window endpoint truth table and UINT32_MAX comparisons are direct interval algebra; no increments at the maximum.','Tagged packet expected fields are independently decoded from the literal 5+3-bit header and payload bytes; malformed frame declares four payload bytes while only three are present.','Nibble patch expected byte 0x9D is computed as (0xAD & ~0x78) | (3 << 3); preserved bit groups and size are fixed literals.'],'results':results,'all_passed':all(x['compile_exit_code']==0 and x['run_exit_code']==0 for x in results),'runtime_caveat':'Exact app source against actual pinned libraries on host only; no firmware SDK/device claim.'}
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({'all_passed':report['all_passed'],'results':[(x['candidate_id'],x['compile_exit_code'],x['run_exit_code'],x['compile_stderr']) for x in results]},indent=2))
 if not report['all_passed']: raise SystemExit(1)
if __name__=='__main__': main()
