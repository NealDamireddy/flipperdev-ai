# Batch 064 test generation

Two native Luna applications were authored for the registered TEST-only family `scale_manchester_codec`. Both use only the pinned public decoder interface and fabricated event enums; neither performs RF activity or makes pulse-timing/device claims. The first validates a multi-event trace with a non-emitting prefix. The second validates the source's same-state invalid-transition recovery and output preservation.

All four registered encoder/decoder source paths remain bound in each seed. The exact apps were compiled and run against the pinned decoder implementation; the encoder source is retained as family provenance but is not linked because neither app calls encoder APIs. Source, license, fixed transition trace, and command evidence are in `data/luna_dataset_1800/host_oracle_trial/batch064_manchester/report.json`. Fresh SDK verification remains for independent review.
