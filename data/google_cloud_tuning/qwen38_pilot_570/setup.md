# Google Cloud tuning pilot

- Project: `My First Project` (`project-e1d3332f-7031-4e06-9a0`)
- Agent Platform API: enabled on 2026-10-29
- Base model: Qwen 3.8 27B
- Method: supervised fine tuning with LoRA
- Tuned model name: `flipperdev-qwen38-lora-pilot-570`
- Region: `us-central1` (Iowa)
- Private Cloud Storage bucket: `gs://flipperdev-qwen38-tuning-e1d3332f`
- Output directory: `gs://flipperdev-qwen38-tuning-e1d3332f/checkpoints/pilot-570`
- Epochs: 1; learning rate: 0.0001; adapter size: 16
- Validation: enabled; Google-managed encryption

## Dataset

`train.jsonl` has 381 examples and `validation.jsonl` has 98. The 91 test examples are reserved for later evaluation and must not be uploaded as training or validation data. Checksums and source provenance are in `manifest.json`.

## Current state

The user submitted the managed tuning job on 2026-10-30 at 12:06:40 AM Pacific. Job ID `7306075073729789952` in `us-central1` used `gs://flipperdev-qwen38-tuning-e1d3332f/train.jsonl` and `gs://flipperdev-qwen38-tuning-e1d3332f/validation.jsonl`, with the settings above. The dataset page showed 479 total messages. At the user's request, the job was cancelled; Google Cloud Console showed the terminal status **Cancelled** and an update time of 2026-10-30 at 12:09:59 AM Pacific. No tuned model quality outcome is available. Charges, if any, have not been checked.

Job page: https://console.cloud.google.com/agent-platform/tuning/locations/us-central1/tuningJob/7306075073729789952/monitor?project=project-e1d3332f-7031-4e06-9a0
