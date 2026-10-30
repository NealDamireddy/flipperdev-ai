import json
from pathlib import Path
B=Path('data/luna_dataset_1800/batches')
root=Path('data/luna_dataset_1800')
rows=[json.loads(x) for x in (B/'batch_021/train_candidates_revision2.jsonl').read_text().splitlines()]
for row in rows:
    if row['seed']['candidate_id']=='b021_train_repair_b004_train_str_04':
        accepted=None
        for line in (B/'batch_004/revision2/run/release/train.jsonl').read_text().splitlines():
            rec=json.loads(line)
            if rec.get('candidate_id')=='b004_train_str_04': accepted=rec
        assert accepted and accepted['accepted'] is True
        row['seed']['exact_answer_files']=accepted['exact_answer_files']
        row['seed']['architectural_explanation']='Use a four-byte removal span beginning at offset two so the hyphen plus three digits are replaced by Q, yielding ABQ-Z; retain the original expected-result assertion and cleanup.'
        row['transformation_description']='Correct answer files to match currently accepted B004 revision2 length-four span behavior'
# preserve all other data and original behavior inputs
out=B/'batch_021/train_candidates_revision3.jsonl'
out.write_text(''.join(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows))
# Host gate inputs: exact bad original and corrected accepted output for each task.
for i,row in enumerate(rows):
    cid=row['seed']['candidate_id']
    for state,files in [('original_broken',row['behavior_initial_files']),('corrected',row['seed']['exact_answer_files'])]:
        test=dict(row)
        test['seed']=dict(row['seed'])
        test['seed']['exact_answer_files']=files
        p=B/f'batch_021/train_scratch/{cid}_{state}.jsonl'
        p.write_text(json.dumps(test,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n')
print(out)
