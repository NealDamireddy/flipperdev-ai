# Batch 060 GPIO input polling novelty cards

All five rows target the registered input-only `train_hal_external_gpio_polling` family. They use explicit app-level exclusive-use preconditions; the HAL provides no ownership lease. They configure only reviewed connector inputs and restore Analog/PullNo/Low. They contain no output, interrupt, debug, speaker, IR, USB, or internal pin behavior.

- **`b060_train_gpio_active_low_debounce`**: one active-low input, consensus of two reads, preserve last stable state on disagreement. Synthetic tests cover stable press/release and unsettled rollback.
- **`b060_train_gpio_polarity_mask`**: normalize active-high and active-low pins independently into a two-bit logical snapshot; synthetic polarity checks differ from the one-pin consensus state machine.
- **`b060_train_gpio_transition_summary`**: accumulate rising/falling transition counts from a sequence and apply the same transition function to one live sample; pure summary differs from debounce filtering.
- **`b060_train_gpio_two_pin_mode_selector`**: map all four normalized two-pin combinations to explicit app modes with no sampling history; deterministic decoding differs from event summary and polarity mask.
- **`b060_train_gpio_whitelisted_profile`**: transactionally select a named polling profile from only the six allowed connector pins; invalid/debug names preserve the previous profile before the chosen pin is initialized/read/restored.

All synthetic Boolean cases test only app-level logic. They do not simulate physical GPIO state, electrical behavior, noise, or sample timing.
