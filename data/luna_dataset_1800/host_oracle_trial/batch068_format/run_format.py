#!/usr/bin/env python3
import hashlib,json,pathlib,re,subprocess,time
ROOT=pathlib.Path('/Users/nealdamireddy/Documents/ChatGPT/flipper zero')
DATA=ROOT/'data/luna_dataset_1800'; FW=ROOT/'Momentum-Firmware'
SUP=DATA/'host_oracle_trial'; HERE=SUP/'batch068_format'
CAND=DATA/'batches/batch_068/candidates.jsonl'
SOURCES=[FW/'lib/flipper_format/flipper_format.c',FW/'lib/flipper_format/flipper_format_stream.c',FW/'lib/toolbox/stream/stream.c',FW/'lib/toolbox/stream/string_stream.c',FW/'furi/core/string.c',FW/'lib/toolbox/hex.c',FW/'lib/toolbox/strint.c']
def sh(b):return hashlib.sha256(b).hexdigest()
def main():
 out=HERE/'run1'
 if out.exists():raise SystemExit(f'refusing existing output: {out}')
 out.mkdir()
 row=next(json.loads(x) for x in CAND.read_text().splitlines() if json.loads(x)['seed']['candidate_id']=='b068_test_format_uint64_capability_negotiation_01')
 s=row['seed']; cid=s['candidate_id']; fam=next(v for k,v in s['exact_answer_files'].items() if k.endswith('.fam')); c=next(v for k,v in s['exact_answer_files'].items() if k.endswith('.c'))
 entry=re.search(r'entry_point="([^"]+)"',fam).group(1)
 app=out/f'{cid}.c'; app.write_text(c)
 wrapper=out/'host_main.c'; wrapper.write_text(f'#include <stdint.h>\nint32_t {entry}(void*);\nint main(void) {{ return {entry}(0); }}\n')
 cmd=['clang','-std=c11','-D_POSIX_C_SOURCE=200809L','-D_DARWIN_C_SOURCE','-O0','-g','-ffunction-sections','-fdata-sections','-Wno-unused-parameter']
 includes=[SUP/'include',SUP/'deps/mlib',FW,FW/'furi',FW/'lib',FW/'lib/flipper_format',FW/'lib/toolbox',FW/'applications/services']
 for x in includes:cmd+=['-I'+str(x)]
 cmd+=['-include',str(SUP/'include/core/common_defines.h'),'-include','furi.h','-include','strings.h','-include','math.h',str(app),str(wrapper),*map(str,SOURCES),'-Wl,-dead_strip','-lm','-o',str(out/cid)]
 t=time.monotonic(); built=subprocess.run(cmd,capture_output=True,text=True,timeout=60); ct=round(time.monotonic()-t,4)
 ran=None; rt=None
 if built.returncode==0:
  t=time.monotonic();ran=subprocess.run([str(out/cid)],capture_output=True,text=True,timeout=10);rt=round(time.monotonic()-t,4)
 report={'batch':'068','candidate_id':cid,'candidate_path':str(CAND),'candidate_sha256':sh(CAND.read_bytes()),'main_c_sha256':sh(c.encode()),'compiler':subprocess.run(['clang','--version'],capture_output=True,text=True,check=True).stdout.splitlines()[0],'compile_command':cmd,'compile_exit_code':built.returncode,'compile_stderr':built.stderr,'compile_seconds':ct,'run_exit_code':ran.returncode if ran else None,'run_stderr':ran.stderr if ran else None,'run_seconds':rt,'source_sha256':{str(p.relative_to(FW)):sh(p.read_bytes()) for p in SOURCES},'bound_family_sources':s['sha256_hashes'],'license':{'name':'GPL-3.0','path':'Momentum-Firmware/LICENSE','sha256':sh((FW/'LICENSE').read_bytes())},'host_support':'Pinned FlipperFormat, Stream, and FuriString C sources are compiled directly. Host-only assertion/annotation and Darwin stream support shims follow the established Batch 055 runner. FuriString is incidental support; no file/storage APIs used.','oracle':'64-bit selection expected values are fixed literals. Required high-bit support is checked before publishing; optional bits are intersected with support; count mismatch and unsupported required mask preserve a fixed sentinel selection.'}
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({k:report[k] for k in ['compile_exit_code','run_exit_code','compile_stderr','run_stderr','report_path'] if k in report}|{'report_path':str(out/'report.json')},indent=2))
 if built.returncode or not ran or ran.returncode:raise SystemExit(1)
if __name__=='__main__':main()
