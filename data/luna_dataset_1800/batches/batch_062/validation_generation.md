# Batch 062 validation generation

One new native Luna validation task was authored in registered family `scale_datetime_calendar_conversion` (split remains validation). The app computes a UTC monthly last-Friday schedule across January–April 2028 using the pinned month-length, timestamp, and weekday APIs. Its expected dates are fixed literals independently checked with Python's Gregorian calendar implementation.

The task does not target train-only string, hex, CRC, or other APIs. It uses only the pinned DateTime library and has no local-time, daylight-saving, device, or hardware assumptions. Candidate source/license/hash evidence and exact host command are in `data/luna_dataset_1800/host_oracle_trial/batch062_datetime/report.json`. RawCandidateSeed schema validation and host compile/run passed. Fresh SDK verification remains independent.
