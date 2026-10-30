import hashlib,json,pathlib
base=pathlib.Path('data/luna_dataset_1800/batches/batch_046')
rows=[json.loads(x) for x in (base/'train_candidates.jsonl').read_text().splitlines()]
for row in rows:
    c=row['seed']['exact_answer_files']['main.c']
    if row['seed']['candidate_id']=='b046_train_extend_canvas_trace_range_stats':
        c=c.replace('#include <furi.h>\n', '#include <furi.h>\n#include <inttypes.h>\n',1)
        c=c.replace('"%u-%u lo%d hi%d m%d", (unsigned)first, (unsigned)last, minimum, maximum, mean', '"%u-%u lo%d hi%d m%" PRId32, (unsigned)first, (unsigned)last, minimum, maximum, mean')
        if 'PRId32' not in c:
            raise RuntimeError('format fix did not apply')
        row['seed']['exact_answer_files']['main.c']=c
out=base/'train_candidates_revision2.jsonl'
out.write_text(''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n' for r in rows))
print(out)
print(hashlib.sha256(out.read_bytes()).hexdigest())
