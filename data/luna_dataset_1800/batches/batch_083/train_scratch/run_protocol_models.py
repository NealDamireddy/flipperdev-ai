import json, hashlib, subprocess
from pathlib import Path
ROOT=Path.cwd()
DATA=ROOT/'data/luna_dataset_1800'
rows={}
for batch in (83,85):
    for line in open(DATA/f'batches/batch_{batch:03d}/train_candidates.jsonl'):
        row=json.loads(line); rows[row['seed']['candidate_id']]=row
out=DATA/'host_oracle_trial/b083_b085_protocol_models'
out.mkdir(parents=True,exist_ok=True)

def between(src, start, end):
    return src[src.index(start):src.index(end,src.index(start))]

def build_test(cid, prefix, harness):
    row=rows[cid]
    src=row['seed']['exact_answer_files']['main.c']
    text='#include <stddef.h>\n'+prefix+harness
    cfile=out/f'{cid}.c'; exe=out/cid
    cfile.write_text(text)
    source_sha=hashlib.sha256(cfile.read_bytes()).hexdigest()
    subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',str(cfile),'-o',str(exe)],check=True)
    result=subprocess.run([str(exe)],timeout=5,capture_output=True,text=True)
    if result.returncode != 0:
        raise RuntimeError(f'{cid} exited {result.returncode}: {result.stderr}')
    return {'candidate_id':cid,'exit_code':0,'model_source_sha256':source_sha,'binary_sha256':hashlib.sha256(exe.read_bytes()).hexdigest(),'scope':'exact pure reducer/helper code extracted from candidate main.c; no thread or RTOS behavior simulated'}

results=[]
# Exact reply types and correlation reducer.
s=rows['b083_train_worker_generation_correlated_reply']['seed']['exact_answer_files']['main.c']
reply_type=between(s,'typedef struct {\n    uint32_t generation;\n    uint32_t key;\n    uint32_t value;\n    int32_t status;\n} QueryReply;','\ntypedef struct {\n    FuriMessageQueue* requests;')
selection_type=between(s,'typedef struct {\n    uint32_t generation;\n    uint32_t key;\n    uint32_t value;\n    bool found;\n} ReplySelection;','\nstatic bool apply_reply')
helper=between(s,'static bool apply_reply(','\nstatic int32_t query_worker')
prefix='#include <stdbool.h>\n#include <stdint.h>\n#include <stddef.h>\n'+reply_type+'\n'+selection_type+'\n'+helper+'\n'
harness='''int main(void) {\n    ReplySelection s={.generation=8U,.key=4U,.value=999U,.found=false};\n    QueryReply stale={.generation=7U,.key=4U,.value=41U,.status=0};\n    QueryReply wrong={.generation=8U,.key=3U,.value=33U,.status=0};\n    QueryReply match={.generation=8U,.key=4U,.value=44U,.status=0};\n    if(apply_reply(&s,&stale)||s.found||s.value!=999U) return 1;\n    if(apply_reply(&s,&wrong)||s.found||s.value!=999U) return 2;\n    if(!apply_reply(&s,&match)||!s.found||s.value!=44U) return 3;\n    return 0;\n}\n'''
results.append(build_test('b083_train_worker_generation_correlated_reply',prefix,harness))

# Exact chunk event reducer and chunk-total helper.
s=rows['b083_train_worker_chunk_cancel_ack']['seed']['exact_answer_files']['main.c']
prefix='#include <assert.h>\n#include <stdbool.h>\n#include <stdint.h>\n#define furi_check(x) assert(x)\n'
prefix+=between(s,'enum { CHUNK_COUNT','typedef struct {\n    FuriMessageQueue* commands;')
prefix+='\n'+between(s,'static const uint32_t chunks[','\nstatic int32_t chunk_worker')
harness='''int main(void) {\n    ProtocolState s={0};\n    WorkerEvent p1={.kind=EVENT_PROGRESS,.chunks_done=1U,.total=3U};\n    WorkerEvent p2={.kind=EVENT_PROGRESS,.chunks_done=2U,.total=15U};\n    WorkerEvent cancel={.kind=EVENT_CANCELLED,.chunks_done=2U,.total=15U};\n    if(!consume_worker_event(&s,&p1)||s.total!=3U) return 1;\n    if(!consume_worker_event(&s,&p2)||s.total!=15U) return 2;\n    if(!consume_worker_event(&s,&cancel)||!s.terminal||s.chunks_done!=2U) return 3;\n    if(consume_worker_event(&s,&p2)) return 4;\n    return 0;\n}\n'''
results.append(build_test('b083_train_worker_chunk_cancel_ack',prefix,harness))

# Exact terminal-marker sample reducer.
s=rows['b083_train_worker_batch_end_marker']['seed']['exact_answer_files']['main.c']
prefix='#include <stdbool.h>\n#include <stddef.h>\n#include <stdint.h>\nenum { MESSAGE_SAMPLE = 1U, MESSAGE_END = 2U };\n'
prefix+=between(s,'typedef struct { uint32_t kind; uint32_t sequence; uint32_t value; } StreamMessage;','\ntypedef struct { FuriMessageQueue* output; } ProducerContext;')
prefix+='\n'+between(s,'static bool consume_sample(','\nint32_t b083_train_worker_batch_end_marker_app')
harness='''int main(void) {\n    StreamMessage m[4]={{.kind=MESSAGE_SAMPLE,.sequence=1U,.value=6U},{.kind=MESSAGE_SAMPLE,.sequence=2U,.value=11U},{.kind=MESSAGE_SAMPLE,.sequence=3U,.value=17U},{.kind=MESSAGE_SAMPLE,.sequence=4U,.value=20U}};\n    uint32_t seq=1U,count=0U,total=0U;\n    for(size_t i=0U;i<4U;i++) if(!consume_sample(&m[i],&seq,&count,&total)) return 1;\n    if(count!=4U||total!=54U||seq!=5U) return 2;\n    StreamMessage end={.kind=MESSAGE_END,.sequence=4U,.value=0U};\n    if(consume_sample(&end,&seq,&count,&total)) return 3;\n    return 0;\n}\n'''
results.append(build_test('b083_train_worker_batch_end_marker',prefix,harness))

# Exact error-result reducer.
s=rows['b085_train_worker_error_atomic_drain']['seed']['exact_answer_files']['main.c']
prefix='#include <stdbool.h>\n#include <stdint.h>\nenum { COMMAND_COUNT=3U, RESULT_VALUE=1U, RESULT_COMPLETE=2U, RESULT_ERROR=3U };\n'
prefix+=between(s,'typedef struct { uint32_t kind; uint32_t index; uint32_t value; int32_t error; } WorkerResult;','\ntypedef struct { FuriMessageQueue* commands;')
prefix+='\n'+between(s,'typedef struct { uint32_t committed[COMMAND_COUNT]; } AppOutput;','\nstatic int32_t validate_worker')
prefix+='\n'+between(s,'static bool apply_value_result(','\nint32_t b085_train_worker_error_atomic_drain_app')
harness='''int main(void) {\n    AppOutput out={.committed={700U,800U,900U}};\n    WorkerResult error={.kind=RESULT_ERROR,.index=1U,.value=0U,.error=-17};\n    if(apply_value_result(&out,&error)) return 1;\n    if(out.committed[0]!=700U||out.committed[1]!=800U||out.committed[2]!=900U) return 2;\n    WorkerResult value={.kind=RESULT_VALUE,.index=1U,.value=16U,.error=0};\n    if(!apply_value_result(&out,&value)||out.committed[1]!=16U) return 3;\n    return 0;\n}\n'''
results.append(build_test('b085_train_worker_error_atomic_drain',prefix,harness))

# Exact progress/final message reducer.
s=rows['b085_train_worker_coalesced_progress_final']['seed']['exact_answer_files']['main.c']
prefix='#include <stdbool.h>\n#include <stdint.h>\nenum { JOB_COUNT=2U, STEPS_PER_JOB=3U };\nenum { MESSAGE_PROGRESS=1U, MESSAGE_FINAL=2U };\n'
prefix+=between(s,'typedef struct { uint32_t kind; uint32_t job_id; uint32_t step; uint32_t value; } JobMessage;','\ntypedef struct { FuriMessageQueue* output;')
prefix+=between(s,'typedef struct {\n    uint32_t final_mask;','\nstatic const uint32_t job_values')
prefix+='\n'+between(s,'static bool consume_job_message(','\nstatic void check_final_only_reducer')
harness='''int main(void) {\n    JobSummary s={0};\n    JobMessage final0={.kind=MESSAGE_FINAL,.job_id=0U,.step=3U,.value=24U};\n    JobMessage final1={.kind=MESSAGE_FINAL,.job_id=1U,.step=3U,.value=15U};\n    if(!consume_job_message(&s,&final0)||!consume_job_message(&s,&final1)) return 1;\n    if(s.final_mask!=3U||s.final_values[0]!=24U||s.final_values[1]!=15U) return 2;\n    if(consume_job_message(&s,&final1)) return 3;\n    JobSummary p={0};\n    JobMessage progress={.kind=MESSAGE_PROGRESS,.job_id=0U,.step=2U,.value=14U};\n    JobMessage stale_progress={.kind=MESSAGE_PROGRESS,.job_id=0U,.step=1U,.value=6U};\n    if(!consume_job_message(&p,&progress)||consume_job_message(&p,&stale_progress)) return 4;\n    return 0;\n}\n'''
results.append(build_test('b085_train_worker_coalesced_progress_final',prefix,harness))
report={'title':'B083/B085 exact extracted pure protocol model checks','limitations':'These compile and execute only the exact pure reducers/helpers extracted from candidate C. They do not simulate FuriThread, FuriMessageQueue, RTOS scheduling, blocking, or queue wakeups. Fresh SDK and independent lifecycle review remain required.','compiler':'cc -std=c11 -Wall -Wextra -Werror','runs':results}
path=out/'report.json';path.write_text(json.dumps(report,indent=2)+'\n')
print('passed',len(results),'/5')
for item in results: print(item['candidate_id'],item['model_source_sha256'])
print('report_sha256',hashlib.sha256(path.read_bytes()).hexdigest())
