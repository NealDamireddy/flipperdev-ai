# Batch 051 novelty cards

Current selected TRAIN export and prior queue examples were compared before authoring. The older message-queue rows cover allocation/introspection, FIFO ordering, saturation, and empty nonblocking reads; they do not cover event-loop readiness, event-loop owner-thread callbacks, pending completion, or loop timers.

| Candidate | Behavior | Distinction |
|---|---|---|
| `b051_train_loop_preloaded_01` | Preload jobs before a default level-triggered subscription; callback drains them. | Tests subscribe-time readiness, unlike manually polling or queue FIFO examples. |
| `b051_train_loop_edge_batch_01` | Edge subscription to an initially empty queue, then post a complete batch before running; callback drains the batch. | Exercises edge notification and coalesced pending notifications without requiring one callback per put. |
| `b051_train_loop_deferred_finish_01` | Drain queue in event callback, pend an owner-thread completion callback, then stop from completion. | Separates notification/drain from completion and teardown. |
| `b051_train_loop_timer_publish_01` | Drain a sample batch, aggregate, and publish one snapshot from a one-shot loop timer. | Queue-driven deferred aggregation with timer-owned publication; it makes no elapsed-time claim. |
| `b051_train_loop_shutdown_01` | Process update records until a queue shutdown command, stop, unsubscribe, and release resources. | Models a control-message-driven service shutdown with explicit subscription lifetime. |

All examples avoid `FuriEventLoopEventFlagOnce`, semaphore/event-flag/stream-buffer/thread-flag subscriptions, and timing assertions. Each loop is created and managed on its creating thread; callbacks return `void`; queue reads are nonblocking; subscriptions are removed before queue free.
