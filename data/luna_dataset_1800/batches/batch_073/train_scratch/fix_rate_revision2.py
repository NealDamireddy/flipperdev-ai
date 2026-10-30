import json,hashlib
from pathlib import Path
root=Path('data/luna_dataset_1800');b=root/'batches/batch_073';rows=[json.loads(x) for x in (b/'train_candidates.jsonl').read_text().splitlines()]
r=next(x for x in rows if x['seed']['candidate_id']=='b073_train_rate_limited_event_aggregation');key='main.c';c=r['seed']['exact_answer_files'][key]
c=c.replace('RateStage staged[3]={{0}};','''RateStage staged[3]={
        {.key={0},.last_emitted=0U,.emitted=0U,.suppressed=0U},
        {.key={0},.last_emitted=0U,.emitted=0U,.suppressed=0U},
        {.key={0},.last_emitted=0U,.emitted=0U,.suppressed=0U},
    };''')
c=c.replace('RateSummary next_summary={0};','RateSummary next_summary={.emitted={0U,0U,0U},.suppressed={0U,0U,0U}};')
c=c.replace('        } else if(event->timestamp-staged[slot].last_emitted>=10U) {','''        } else if(event->timestamp<staged[slot].last_emitted) {
            return false;
        } else if(event->timestamp-staged[slot].last_emitted>=10U) {''')
c=c.replace('RateSummary summary={0};','RateSummary summary={.emitted={0U,0U,0U},.suppressed={0U,0U,0U}};')
needle='''    furi_check(state_count==2U && rate_state_matches(states,0U,"radio",21U,3U,2U));
    furi_check(rate_summary_matches(&summary,&prior_summary));
    simple_array_free(states);'''
replacement='''    furi_check(state_count==2U && rate_state_matches(states,0U,"radio",21U,3U,2U));
    furi_check(rate_summary_matches(&summary,&prior_summary));
    const RateEvent stale_prior_batch[]={{20U,"radio",2U}};
    furi_check(!process_rate_events(stale_prior_batch,1U,states,&state_count,&summary));
    furi_check(state_count==2U && rate_state_matches(states,0U,"radio",21U,3U,2U));
    furi_check(rate_summary_matches(&summary,&prior_summary));
    const RateEvent next_batch[]={{31U,"radio",2U}};
    furi_check(process_rate_events(next_batch,1U,states,&state_count,&summary));
    furi_check(summary.emitted[2]==1U && rate_state_matches(states,0U,"radio",31U,4U,2U));
    simple_array_free(states);'''
assert needle in c
c=c.replace(needle,replacement)
r['seed']['exact_answer_files'][key]=c
r['seed']['developer_prompt']=r['seed']['developer_prompt'].replace('nondecreasing timestamp','nondecreasing timestamp both within a batch and relative to each key\'s persisted last-emitted time').replace('Reject out-of-order time, invalid severity','Reject out-of-order time, a timestamp earlier than a persisted key timestamp, invalid severity')
r['seed']['architectural_explanation']=r['seed']['architectural_explanation']+' Before rate subtraction, each event timestamp is checked against that key\'s persisted last-emitted timestamp to prevent unsigned underflow across separate batches; stale batches are rejected without commit.'
out=b/'train_candidates_revision2.jsonl';out.write_text(''.join(json.dumps(x,sort_keys=True,separators=(',',':'))+'\n' for x in rows))
print(hashlib.sha256(out.read_bytes()).hexdigest())
