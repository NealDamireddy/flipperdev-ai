import hashlib,json,pathlib
base=pathlib.Path('data/luna_dataset_1800/batches/batch_044')
rows=[json.loads(line) for line in (base/'train_candidates_revision2.jsonl').read_text().splitlines()]
for row in rows:
    seed=row['seed']
    if seed['candidate_id']!='b044_train_timer_restart_pending_arm':
        continue
    seed['developer_prompt']=(
        'Create a one-shot timer that reports its id and context generation through a one-slot queue. Start it with a positive one-tick interval, '
        'wait for and verify generation 1, then call the app-thread timer flush barrier before changing the callback context to generation 2. '
        'Call `furi_timer_restart` on the completed timer with another positive one-tick interval, flush timer commands, and wait for a second record '
        'whose id is unchanged and generation is 2. This makes restart observable without asserting elapsed time. Keep the callback nonblocking and '
        'the queue and context alive until `furi_timer_free` returns.\n\n'
        'Use only the one-shot FuriTimer lifecycle. The callback must not block, call GUI APIs, or free/flush its own timer. Keep callback context valid '
        'through app-thread teardown. Use positive ticks strictly below `portMAX_DELAY`; do not claim wall-clock timing or use `is_running` as a completion test.\n\n'
    )
    seed['architectural_explanation']=(
        'The app observes a first one-shot event, flushes the timer service before mutating callback state, and restarts the expired one-shot timer. '
        'A second barrier makes the restart command observable before the app waits for generation 2. Thus the test proves two distinct tagged callback '
        'generations without relying on elapsed-time measurements or racing context updates.'
    )
    row['scenario']='Restart completed one-shot with a new generation'
    c=seed['exact_answer_files']['main.c']
    old='''    furi_check(furi_timer_start(timer, FuriWaitForever - 1U) == FuriStatusOk);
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
'''
    new='''    furi_check(furi_timer_start(timer, 1U) == FuriStatusOk);
    TimerMessage first_message = {0};
    furi_check(furi_message_queue_get(queue, &first_message, FuriWaitForever) == FuriStatusOk);
    furi_check(first_message.id == 44U && first_message.generation == 5U);
    furi_timer_flush();
    context.generation = 6U;
    furi_check(furi_timer_restart(timer, 1U) == FuriStatusOk);
    furi_timer_flush();
    TimerMessage second_message = {0};
    furi_check(furi_message_queue_get(queue, &second_message, FuriWaitForever) == FuriStatusOk);
    furi_check(second_message.id == 44U && second_message.generation == 6U);
'''
    if old not in c:
        raise RuntimeError('expected revision2 restart body not found')
    seed['exact_answer_files']['main.c']=c.replace(old,new)
out=base/'train_candidates_revision3.jsonl'
out.write_text(''.join(json.dumps(r,sort_keys=True,ensure_ascii=False)+'\n' for r in rows))
print(out)
print(hashlib.sha256(out.read_bytes()).hexdigest())
