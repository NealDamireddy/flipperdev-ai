import hashlib,json,pathlib
base=pathlib.Path('data/luna_dataset_1800/batches/batch_044')
rows=[json.loads(line) for line in (base/'train_candidates.jsonl').read_text().splitlines()]
for row in rows:
    seed=row['seed']; files=seed['exact_answer_files']; c=files['main.c']
    c=c.replace('    furi_check(queue != NULL);\n','')
    c=c.replace('    furi_check(timer != NULL);\n','')
    c=c.replace('    furi_check(first != NULL && second != NULL);\n','')
    if seed['candidate_id']=='b044_train_timer_restart_pending_arm':
        seed['developer_prompt']=(
            'Create a one-shot timer with a callback that emits a fixed completion record. Queue a long start, '
            'request restart with a valid short interval, and flush so those scheduling commands are processed. '
            'Then request stop and flush again. Since a callback may already have run before the stop is processed, '
            'drain and accept either zero or one tagged record; reject duplicates or a wrong tag. This scenario '
            'checks restart-command ordering and race-safe cancellation without assuming the callback must or must not run. '
            'Keep the callback context and queue alive through timer free.\n\n'
            'Use only the one-shot FuriTimer lifecycle. The callback must not block, call GUI APIs, or free/flush its own timer. '
            'Keep callback context valid through app-thread teardown. Use positive tick values strictly below `portMAX_DELAY`; '
            'do not claim wall-clock timing or infer callback completion from stop.\n\n'
        )
        seed['architectural_explanation']=(
            'The app queues start then restart, flushes those scheduling commands, and subsequently stops and flushes. '
            'A callback may race either the restart observation or cancellation, so the independent oracle allows zero '
            'or one correctly tagged record. Duplicate records and stale tags fail.'
        )
        row['scenario']='Restart command followed by race-safe cancellation'
        c=c.replace('''    furi_check(furi_timer_start(timer, FuriWaitForever - 1U) == FuriStatusOk);
    furi_check(furi_timer_restart(timer, 1U) == FuriStatusOk);
    furi_timer_flush();
    TimerMessage message = {0};
    furi_check(furi_message_queue_get(queue, &message, FuriWaitForever) == FuriStatusOk);
    furi_check(message.id == 44U && message.generation == 5U);
    furi_timer_free(timer);
''','''    furi_check(furi_timer_start(timer, FuriWaitForever - 1U) == FuriStatusOk);
    furi_check(furi_timer_restart(timer, 1U) == FuriStatusOk);
    furi_timer_flush();
    furi_check(furi_timer_stop(timer) == FuriStatusOk);
    furi_timer_flush();
    TimerMessage message = {0};
    FuriStatus status = FuriStatusOk;
    uint32_t count = 0U;
    while((status = furi_message_queue_get(queue, &message, 0U)) == FuriStatusOk) {
        furi_check(message.id == 44U && message.generation == 5U);
        count++;
    }
    furi_check(status == FuriStatusErrorResource);
    furi_check(count <= 1U);
    furi_timer_free(timer);
''')
        if 'count <= 1U' not in c:
            raise RuntimeError('restart replacement did not match source')
    files['main.c']=c
out=base/'train_candidates_revision2.jsonl'
out.write_text(''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n' for r in rows))
print(out)
print(hashlib.sha256(out.read_bytes()).hexdigest())
