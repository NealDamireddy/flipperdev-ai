import json, hashlib, sys
from pathlib import Path
sys.path.insert(0, 'src')
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed
base = Path('data/luna_dataset_1800/batches/batch_077')
row = json.loads((base / 'train_candidates.jsonl').read_text())
seed = row['seed']
seed['developer_prompt'] = (
    'Create a complete external app using the real NumberInput view to edit a calibration scale '
    'in micrometers per sensor tick, bounded to 1..5000. Convert the raw tick readings '
    '{0, 100, 1250, 300000} to tenths of a millimeter using nearest-integer rounding. '
    'Keep the current scale and all four committed converted readings unchanged until Save. '
    'On Save, calculate every proposed reading with a wide unsigned intermediate; if any '
    'result exceeds 1,000,000 tenths of a millimeter, reject the entire change and preserve '
    'the prior scale and all prior readings. Back also cancels without changing committed '
    'state. Verify scale 250 produces {0, 250, 3125, 750000}, scale 1 produces '
    '{0, 1, 13, 3000}, and scale 5000 is rejected because the last reading exceeds the limit. '
    'Use a real NumberInput view, install its result callback before attachment, keep callback '
    'state alive until view detachment, and release the holder before freeing the module.'
)
seed['architectural_explanation'] = (
    'The app stages an integer micrometers-per-tick scale and derives tenths-of-millimeter '
    'readings with (ticks * scale + 50) / 100 using uint64_t arithmetic. Since one tenth of '
    'a millimeter is 100 micrometers, the divisor and rounding offset match the stated output '
    'unit. Conversion is transactional: every result is checked against the display domain '
    'before any committed field is updated. The fixed vectors cover zero, a half-tenth rounding '
    'boundary, a normal value, and an all-or-nothing upper-bound rejection. Back and rejected '
    'Save leave the prior calibration intact. This is source/API-grounded GUI code; no device '
    'interaction or visual behavior is claimed.'
)
c = seed['exact_answer_files']['main.c']
c = c.replace('{0U, 100U, 1250U, 3000000U}', '{0U, 100U, 1250U, 300000U}')
c = c.replace('(product + 500U) / 1000U', '(product + 50U) / 100U')
c = c.replace('{0U, 25U, 313U, 750000U}', '{0U, 250U, 3125U, 750000U}')
c = c.replace('{0U, 0U, 1U, 3000U}', '{0U, 1U, 13U, 3000U}')
c = c.replace('furi_check(scale_one[0] == 0U && scale_one[1] == 0U && scale_one[2] == 1U && scale_one[3] == 3000U);', 'for(size_t i = 0U; i < SAMPLE_COUNT; i++) {\n        furi_check(scale_one[i] == scale_one_expected[i]);\n    }')
seed['exact_answer_files']['main.c'] = c
RawCandidateSeed.model_validate(seed)
out = base / 'train_candidates_revision2.jsonl'
out.write_text(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')
print(hashlib.sha256(out.read_bytes()).hexdigest())
