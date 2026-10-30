import hashlib
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, "src")
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed

ROOT = pathlib.Path("data/luna_dataset_1800")
REGISTRY = json.loads((ROOT / "family_registry.json").read_text())
family = next(item for item in REGISTRY["families"] if item["family"] == "train_hal_speaker_owned_playback")
PIN = "d3f89dfe2ef6b01839201598e9be1590cba80322"
FW = pathlib.Path("Momentum-Firmware")
source_paths = family["sources"]
assert subprocess.check_output(["git", "-C", str(FW), "rev-parse", "HEAD"], text=True).strip() == PIN
sha_hashes = {path: hashlib.sha256((FW / path).read_bytes()).hexdigest() for path in source_paths}
blob_hashes = {
    path: subprocess.check_output(["git", "-C", str(FW), "rev-parse", f"HEAD:{path}"], text=True).strip()
    for path in source_paths
}

APPS = [
    {
        "suffix": "speaker_acquire_fallback",
        "scenario": "Speaker acquire contention preserves pending alert state",
        "prompt": "Create a complete external app that attempts one bounded speaker acquire for a pending alert. If acquire fails, preserve the alert's pending flag and completion count and make no speaker operation or release call. If it succeeds, start one validated cue, stop it, update the app state, and release exactly once. Do not claim sound was emitted.",
        "explanation": "The speaker lock is an API-owned lease. The false acquire branch returns without calling start/stop/release, while the successful branch performs the complete stop/release cleanup before publishing completion.",
        "code": r'''#include <furi.h>
#include <furi_hal_speaker.h>
#include <stdint.h>

typedef struct {
    bool pending;
    uint32_t completed;
} AlertState;

static bool play_pending_alert(AlertState* state, uint32_t timeout) {
    if(state == NULL || !state->pending) {
        return false;
    }
    if(!furi_hal_speaker_acquire(timeout)) {
        return false;
    }
    furi_hal_speaker_start(880.0f, 0.5f);
    furi_hal_speaker_stop();
    furi_hal_speaker_release();
    state->pending = false;
    state->completed++;
    return true;
}

int32_t ENTRY(void* context) {
    UNUSED(context);
    AlertState state = {.pending = true, .completed = 4U};
    AlertState before = state;
    bool played = play_pending_alert(&state, 10U);
    if(!played) {
        furi_check(state.pending == before.pending);
        furi_check(state.completed == before.completed);
    } else {
        furi_check(!state.pending);
        furi_check(state.completed == before.completed + 1U);
    }
    return 0;
}
''',
    },
    {
        "suffix": "speaker_validated_sequence",
        "scenario": "Prevalidated bounded speaker sequence lifecycle",
        "prompt": "Create a complete external app for a short three-note cue. Validate every frequency in 20..8000 Hz, every volume in 0..1, and every duration against the app's fixed nonzero upper bound before attempting speaker acquire. The range conjunction must reject NaN and infinities. On invalid input, do not acquire. On failed acquire, do not call speaker operations or release. On success, start and stop each validated note under the same lease and release once after the sequence. No acoustic or timing claims.",
        "explanation": "The entire cue is preflighted before lease acquisition, so a bad later note cannot leave a partially played sequence. The hardware path has one acquire and one terminal release, with each note explicitly stopped.",
        "code": r'''#include <furi.h>
#include <furi_hal_speaker.h>
#include <math.h>
#include <stdint.h>

typedef struct {
    float frequency;
    float volume;
    uint32_t duration_ms;
} CueNote;

static bool valid_note(const CueNote* note) {
    if(note == NULL) {
        return false;
    }
    if(!(note->frequency >= 20.0f && note->frequency <= 8000.0f)) {
        return false;
    }
    if(!(note->volume >= 0.0f && note->volume <= 1.0f)) {
        return false;
    }
    if(note->duration_ms == 0U || note->duration_ms > 250U) {
        return false;
    }
    return true;
}

static bool valid_sequence(const CueNote* notes, size_t count) {
    if(notes == NULL || count == 0U || count > 3U) {
        return false;
    }
    for(size_t i = 0U; i < count; i++) {
        if(!valid_note(&notes[i])) {
            return false;
        }
    }
    return true;
}

static void play_sequence(const CueNote* notes, size_t count) {
    if(!valid_sequence(notes, count)) {
        return;
    }
    if(!furi_hal_speaker_acquire(10U)) {
        return;
    }
    for(size_t i = 0U; i < count; i++) {
        furi_hal_speaker_start(notes[i].frequency, notes[i].volume);
        furi_delay_ms(notes[i].duration_ms);
        furi_hal_speaker_stop();
    }
    furi_hal_speaker_release();
}

int32_t ENTRY(void* context) {
    UNUSED(context);
    const CueNote sequence[] = {
        {.frequency = 440.0f, .volume = 0.35f, .duration_ms = 30U},
        {.frequency = 660.0f, .volume = 0.45f, .duration_ms = 30U},
        {.frequency = 880.0f, .volume = 0.55f, .duration_ms = 30U},
    };
    CueNote invalid = {.frequency = NAN, .volume = 0.5f, .duration_ms = 30U};
    CueNote infinite = {.frequency = INFINITY, .volume = 0.5f, .duration_ms = 30U};
    CueNote bad_volume = {.frequency = 440.0f, .volume = INFINITY, .duration_ms = 30U};
    CueNote bad_duration = {.frequency = 440.0f, .volume = 0.5f, .duration_ms = 251U};
    furi_check(valid_sequence(sequence, 3U));
    furi_check(!valid_note(&invalid));
    furi_check(!valid_note(&infinite));
    furi_check(!valid_note(&bad_volume));
    furi_check(!valid_note(&bad_duration));
    play_sequence(sequence, 3U);
    return 0;
}
''',
    },
    {
        "suffix": "speaker_profile_transaction",
        "scenario": "Atomic speaker profile selection before lease",
        "prompt": "Create a complete external app that stores the current alert profile as frequency and volume. A profile replacement must validate both finite bounded values before changing either stored field. Reject out-of-range, NaN, and infinite values while preserving the previous profile. Only after a valid profile is committed may the app attempt speaker acquire; failed acquisition preserves the committed profile and makes no speaker calls/release. If acquired, play/stop the selected profile and release. Do not claim acoustic output.",
        "explanation": "Profile parsing and validation form an atomic app-state update separate from the HAL lease. Invalid updates leave both prior values untouched, and the resulting valid selection is retained even when speaker acquire is contended.",
        "code": r'''#include <furi.h>
#include <furi_hal_speaker.h>
#include <math.h>
#include <stdint.h>

typedef struct {
    float frequency;
    float volume;
} AlertProfile;

static bool profile_valid(AlertProfile profile) {
    return profile.frequency >= 20.0f && profile.frequency <= 8000.0f &&
           profile.volume >= 0.0f && profile.volume <= 1.0f;
}

static bool profile_replace(AlertProfile* current, AlertProfile requested) {
    if(current == NULL || !profile_valid(requested)) {
        return false;
    }
    *current = requested;
    return true;
}

static bool play_profile(const AlertProfile* profile) {
    if(profile == NULL || !profile_valid(*profile)) {
        return false;
    }
    if(!furi_hal_speaker_acquire(10U)) {
        return false;
    }
    furi_hal_speaker_start(profile->frequency, profile->volume);
    furi_hal_speaker_stop();
    furi_hal_speaker_release();
    return true;
}

int32_t ENTRY(void* context) {
    UNUSED(context);
    AlertProfile current = {.frequency = 440.0f, .volume = 0.4f};
    AlertProfile before = current;
    furi_check(!profile_replace(&current, (AlertProfile){.frequency = 8001.0f, .volume = 0.2f}));
    furi_check(current.frequency == before.frequency && current.volume == before.volume);
    furi_check(!profile_replace(&current, (AlertProfile){.frequency = NAN, .volume = 0.2f}));
    furi_check(current.frequency == before.frequency && current.volume == before.volume);
    furi_check(!profile_replace(&current, (AlertProfile){.frequency = 880.0f, .volume = INFINITY}));
    furi_check(current.frequency == before.frequency && current.volume == before.volume);
    furi_check(profile_replace(&current, (AlertProfile){.frequency = 660.0f, .volume = 0.6f}));
    furi_check(current.frequency == 660.0f && current.volume == 0.6f);
    UNUSED(play_profile(&current));
    return 0;
}
''',
    },
    {
        "suffix": "speaker_zero_volume_resume",
        "scenario": "Explicit mute and restart within one speaker lease",
        "prompt": "Create a complete external app that owns one speaker lease for a cue with an explicit mute transition. Validate the selected frequency and both volumes using the 20..8000 Hz and 0..1 finite comparison bounds before acquiring. If acquire fails, return without speaker calls/release. If it succeeds, start the cue, call set_volume(0.0f) to mute/stop, then call start again with the same frequency and positive bounded volume to resume; stop and release exactly once. Do not assume that setting a positive volume alone restarts a stopped timer, and do not claim sound was emitted.",
        "explanation": "Pinned speaker source makes zero volume stop playback. The explicit second start reinitializes the timer after mute, while the single ownership lease remains held and cleanup is symmetric.",
        "code": r'''#include <furi.h>
#include <furi_hal_speaker.h>
#include <stdint.h>

static bool bounded_frequency(float frequency) {
    return frequency >= 20.0f && frequency <= 8000.0f;
}

static bool bounded_volume(float volume) {
    return volume >= 0.0f && volume <= 1.0f;
}

int32_t ENTRY(void* context) {
    UNUSED(context);
    const float frequency = 523.25f;
    const float initial_volume = 0.65f;
    const float resumed_volume = 0.4f;
    if(!bounded_frequency(frequency) || !bounded_volume(initial_volume) ||
       !bounded_volume(resumed_volume)) {
        return 0;
    }
    if(!furi_hal_speaker_acquire(10U)) {
        return 0;
    }
    furi_hal_speaker_start(frequency, initial_volume);
    furi_hal_speaker_set_volume(0.0f);
    furi_hal_speaker_start(frequency, resumed_volume);
    furi_hal_speaker_stop();
    furi_hal_speaker_release();
    return 0;
}
''',
    },
]

rows = []
for item in APPS:
    candidate_id = f"b058_train_{item['suffix']}"
    entry = candidate_id + "_app"
    application_fam = f'''App(\n    appid="{candidate_id}",\n    name="{candidate_id}",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{entry}",\n    stack_size=2048,\n    fap_category="Examples",\n)\n'''
    code = item["code"].replace("ENTRY", entry)
    seed = {
        "candidate_id": candidate_id,
        "bucket": "B",
        "task_category": "furi_hal_api_usage",
        "task_family": family["family"],
        "origin_type": "pinned_corpus",
        "source_repo": "Momentum-Firmware",
        "repo_key": "momentum",
        "source_paths": source_paths,
        "git_commit": PIN,
        "git_blob_shas": blob_hashes,
        "sha256_hashes": sha_hashes,
        "license": "GPL-3.0",
        "pin_version": 1,
        "developer_prompt": item["prompt"],
        "architectural_explanation": item["explanation"],
        "exact_answer_files": {"application.fam": application_fam, "main.c": code},
        "initial_broken_files": {},
    }
    RawCandidateSeed.model_validate(seed)
    rows.append({
        "seed": seed,
        "split": "train",
        "generator": {
            "model": "gpt-6-luna",
            "effort": "medium",
            "method": "native_agent_authored",
            "session_id": "01a1894c-a0f5-72f0-a65a-ce26afdba55a",
        },
        "scenario": item["scenario"],
    })

out = ROOT / "batches/batch_058/train_candidates.jsonl"
out.write_text("".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows))
print(out, len(rows), hashlib.sha256(out.read_bytes()).hexdigest())
