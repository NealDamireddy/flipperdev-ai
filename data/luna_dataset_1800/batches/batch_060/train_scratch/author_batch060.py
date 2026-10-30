import hashlib
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, "src")
from flipperdev.data_pipeline.pilot_dry_run import RawCandidateSeed

ROOT = pathlib.Path("data/luna_dataset_1800")
REGISTRY = json.loads((ROOT / "family_registry.json").read_text())
family = next(item for item in REGISTRY["families"] if item["family"] == "train_hal_external_gpio_polling")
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
        "suffix": "gpio_active_low_debounce",
        "scenario": "Active-low two-read stable input filter",
        "prompt": "Create a complete external app that polls only gpio_ext_pb3 under an explicit precondition that the app exclusively uses that connector pin for its lifetime. Configure input with pull-up and low speed. Normalize active-low reads, accept a new state only when two consecutive reads agree, and retain the last stable value when they disagree. Test the pure filter with fixed synthetic booleans for stable press, stable release, and disagreement preserving previous state. Read the physical pin only to update an app variable; do not assert its level, timing, or electrical behavior. Restore the pin to Analog/PullNo/Low before return. No IRQ or output modes.",
        "explanation": "The app uses a one-pin two-sample consensus filter with a rollback-to-previous-state rule on disagreement. Its deterministic tests exercise only Boolean state logic; the live pin read is not assigned an expected result. Input setup and teardown match the registered connector-only contract.",
        "code": r'''#include <furi.h>
#include <furi_hal_gpio.h>
#include <furi_hal_resources.h>
#include <stdint.h>

static bool resolve_stable_active_low(bool previous, bool first_raw, bool second_raw) {
    bool first_pressed = !first_raw;
    bool second_pressed = !second_raw;
    if(first_pressed == second_pressed) {
        return first_pressed;
    }
    return previous;
}

int32_t ENTRY(void* context) {
    UNUSED(context);
    furi_check(resolve_stable_active_low(false, false, false));
    furi_check(!resolve_stable_active_low(true, true, true));
    furi_check(resolve_stable_active_low(true, false, true));

    bool stable_pressed = false;
    furi_hal_gpio_init(&gpio_ext_pb3, GpioModeInput, GpioPullUp, GpioSpeedLow);
    bool first_raw = furi_hal_gpio_read(&gpio_ext_pb3);
    furi_delay_ms(4U);
    bool second_raw = furi_hal_gpio_read(&gpio_ext_pb3);
    stable_pressed = resolve_stable_active_low(stable_pressed, first_raw, second_raw);
    UNUSED(stable_pressed);
    furi_hal_gpio_init(&gpio_ext_pb3, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    return 0;
}
''',
    },
    {
        "suffix": "gpio_polarity_mask",
        "scenario": "Normalize mixed-polarity connector snapshot",
        "prompt": "Create a complete external app that polls only gpio_ext_pa6 and gpio_ext_pb2 under an explicit app-level exclusive-use precondition for both pins. Configure PA6 as input/pull-down/low and PB2 as input/pull-up/low. Normalize the two raw values independently (PA6 active-high, PB2 active-low) into a two-bit logical mask. Check the pure normalization helper with synthetic raw pairs, including both-active and neither-active. Read the physical pins only into the resulting mask; do not assert specific pin levels or electrical behavior. Restore both pins to Analog/PullNo/Low on return. No output or IRQ modes.",
        "explanation": "This is a stateless mixed-polarity snapshot, distinct from the previous-state debounce filter. The logical bit mask is built from independent polarity rules, and source-level pin access is limited to two permitted external input pins.",
        "code": r'''#include <furi.h>
#include <furi_hal_gpio.h>
#include <furi_hal_resources.h>
#include <stdint.h>

static bool normalize_level(bool raw, bool active_low) {
    if(active_low) {
        return !raw;
    }
    return raw;
}

static uint8_t make_logical_mask(bool pa6_raw, bool pb2_raw) {
    uint8_t mask = 0U;
    if(normalize_level(pa6_raw, false)) {
        mask |= 1U;
    }
    if(normalize_level(pb2_raw, true)) {
        mask |= 2U;
    }
    return mask;
}

int32_t ENTRY(void* context) {
    UNUSED(context);
    furi_check(make_logical_mask(true, false) == 3U);
    furi_check(make_logical_mask(false, true) == 0U);
    furi_check(make_logical_mask(true, true) == 1U);

    furi_hal_gpio_init(&gpio_ext_pa6, GpioModeInput, GpioPullDown, GpioSpeedLow);
    furi_hal_gpio_init(&gpio_ext_pb2, GpioModeInput, GpioPullUp, GpioSpeedLow);
    uint8_t current_mask = make_logical_mask(
        furi_hal_gpio_read(&gpio_ext_pa6), furi_hal_gpio_read(&gpio_ext_pb2));
    UNUSED(current_mask);
    furi_hal_gpio_init(&gpio_ext_pb2, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    furi_hal_gpio_init(&gpio_ext_pa6, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    return 0;
}
''',
    },
    {
        "suffix": "gpio_transition_summary",
        "scenario": "Bounded rising and falling transition summary",
        "prompt": "Create a complete external app that summarizes logical rising and falling edges from a bounded sequence of Boolean samples. Saturate each uint32 counter rather than wrapping. Verify a fixed synthetic sequence has two rising and one falling transition, while an unchanged sample adds none. Then configure only gpio_ext_pc0 as input/pull-down/low under an explicit app-level exclusive-use precondition, read it once, and update the same summary from the current logical level. Do not assert the physical level or sample timing. Restore the pin to Analog/PullNo/Low. No output/IRQ modes.",
        "explanation": "The transition reducer summarizes changes over a bounded history rather than debouncing or mapping a simultaneous pin snapshot. Saturating counters make the app state well-defined at UINT32_MAX; only synthetic samples receive fixed expected results.",
        "code": r'''#include <furi.h>
#include <furi_hal_gpio.h>
#include <furi_hal_resources.h>
#include <stdint.h>

typedef struct {
    bool initialized;
    bool previous;
    uint32_t rising;
    uint32_t falling;
} EdgeSummary;

static void add_sample(EdgeSummary* summary, bool current) {
    if(summary == NULL) {
        return;
    }
    if(!summary->initialized) {
        summary->initialized = true;
        summary->previous = current;
        return;
    }
    if(current != summary->previous) {
        if(current && summary->rising < UINT32_MAX) {
            summary->rising++;
        }
        if(!current && summary->falling < UINT32_MAX) {
            summary->falling++;
        }
        summary->previous = current;
    }
}

int32_t ENTRY(void* context) {
    UNUSED(context);
    const bool samples[] = {false, true, true, false, true};
    EdgeSummary synthetic = {0};
    for(size_t i = 0U; i < sizeof(samples) / sizeof(samples[0]); i++) {
        add_sample(&synthetic, samples[i]);
    }
    furi_check(synthetic.rising == 2U && synthetic.falling == 1U);
    add_sample(&synthetic, true);
    furi_check(synthetic.rising == 2U && synthetic.falling == 1U);
    EdgeSummary saturated = {.initialized = true, .previous = false, .rising = UINT32_MAX};
    add_sample(&saturated, true);
    furi_check(saturated.rising == UINT32_MAX);

    EdgeSummary live = {0};
    furi_hal_gpio_init(&gpio_ext_pc0, GpioModeInput, GpioPullDown, GpioSpeedLow);
    add_sample(&live, furi_hal_gpio_read(&gpio_ext_pc0));
    UNUSED(live.rising);
    UNUSED(live.falling);
    furi_hal_gpio_init(&gpio_ext_pc0, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    return 0;
}
''',
    },
    {
        "suffix": "gpio_two_pin_mode_selector",
        "scenario": "Two-bit connector mode selection",
        "prompt": "Create a complete external app that maps a simultaneous two-pin logical input into four app modes: 00 Idle, 01 Configure, 10 Capture, and 11 Review. Verify all four synthetic combinations against those exact modes. Poll only gpio_ext_pc1 and gpio_ext_pc3, both input/pull-down/low, under an explicit app-level exclusive-use precondition. Do not claim physical levels or timing. Restore both pins to Analog/PullNo/Low. Use no outputs, interrupts, callbacks, or debug pins.",
        "explanation": "The app decodes a two-bit control state table without history, unlike the edge accumulator, debounce filter, or mixed-polarity mask. Its four exact checks validate only the pure decoder; actual connector values remain device-dependent.",
        "code": r'''#include <furi.h>
#include <furi_hal_gpio.h>
#include <furi_hal_resources.h>
#include <stdint.h>

typedef enum {
    InputModeIdle,
    InputModeConfigure,
    InputModeCapture,
    InputModeReview,
} InputMode;

static InputMode select_mode(bool first, bool second) {
    uint8_t code = 0U;
    if(first) {
        code |= 2U;
    }
    if(second) {
        code |= 1U;
    }
    switch(code) {
    case 0U:
        return InputModeIdle;
    case 1U:
        return InputModeConfigure;
    case 2U:
        return InputModeCapture;
    default:
        return InputModeReview;
    }
}

int32_t ENTRY(void* context) {
    UNUSED(context);
    furi_check(select_mode(false, false) == InputModeIdle);
    furi_check(select_mode(false, true) == InputModeConfigure);
    furi_check(select_mode(true, false) == InputModeCapture);
    furi_check(select_mode(true, true) == InputModeReview);

    furi_hal_gpio_init(&gpio_ext_pc1, GpioModeInput, GpioPullDown, GpioSpeedLow);
    furi_hal_gpio_init(&gpio_ext_pc3, GpioModeInput, GpioPullDown, GpioSpeedLow);
    InputMode selected = select_mode(
        furi_hal_gpio_read(&gpio_ext_pc1), furi_hal_gpio_read(&gpio_ext_pc3));
    UNUSED(selected);
    furi_hal_gpio_init(&gpio_ext_pc3, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    furi_hal_gpio_init(&gpio_ext_pc1, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    return 0;
}
''',
    },
    {
        "suffix": "gpio_whitelisted_profile",
        "scenario": "Transactional external-input profile whitelist",
        "prompt": "Create a complete external app that chooses a named input profile only from PA6, PB2, PB3, PC0, PC1, or PC3. An unknown name such as PB6 or PA7 must leave the previously selected profile unchanged; verify the pure selector with valid and invalid synthetic names. Under an explicit exclusive-use precondition for the selected connector, configure only the chosen pin in input mode with its declared pull and low speed, read it once without asserting a level, then restore that pin to Analog/PullNo/Low. Do not use resource lookup to admit unlisted/debug pins; no output or IRQ modes.",
        "explanation": "The profile selector is a strict transactional whitelist over six permitted connector inputs. It deliberately does not rely on resource-name lookup that can return debug/dangerous pins; state changes only after an exact allowed-name match. The active pin is configured/read/restored without physical-level claims.",
        "code": r'''#include <furi.h>
#include <furi_hal_gpio.h>
#include <furi_hal_resources.h>
#include <string.h>

typedef struct {
    const char* name;
    const GpioPin* pin;
    GpioPull pull;
} InputProfile;

static const InputProfile profiles[] = {
    {"PA6", &gpio_ext_pa6, GpioPullDown},
    {"PB2", &gpio_ext_pb2, GpioPullDown},
    {"PB3", &gpio_ext_pb3, GpioPullUp},
    {"PC0", &gpio_ext_pc0, GpioPullDown},
    {"PC1", &gpio_ext_pc1, GpioPullDown},
    {"PC3", &gpio_ext_pc3, GpioPullDown},
};

static const InputProfile* find_profile(const char* name) {
    if(name == NULL) {
        return NULL;
    }
    for(size_t i = 0U; i < sizeof(profiles) / sizeof(profiles[0]); i++) {
        if(strcmp(name, profiles[i].name) == 0) {
            return &profiles[i];
        }
    }
    return NULL;
}

static bool replace_profile(const InputProfile** current, const char* requested_name) {
    if(current == NULL) {
        return false;
    }
    const InputProfile* requested = find_profile(requested_name);
    if(requested == NULL) {
        return false;
    }
    *current = requested;
    return true;
}

int32_t ENTRY(void* context) {
    UNUSED(context);
    const InputProfile* current = find_profile("PA6");
    furi_check(current != NULL);
    const InputProfile* previous = current;
    furi_check(!replace_profile(&current, "PB6"));
    furi_check(current == previous);
    furi_check(!replace_profile(&current, "PA7"));
    furi_check(current == previous);
    furi_check(replace_profile(&current, "PC3"));
    furi_check(strcmp(current->name, "PC3") == 0);

    furi_hal_gpio_init(current->pin, GpioModeInput, current->pull, GpioSpeedLow);
    bool logical_sample = furi_hal_gpio_read(current->pin);
    UNUSED(logical_sample);
    furi_hal_gpio_init(current->pin, GpioModeAnalog, GpioPullNo, GpioSpeedLow);
    return 0;
}
''',
    },
]

rows = []
for item in APPS:
    candidate_id = f"b060_train_{item['suffix']}"
    entry = candidate_id + "_app"
    application_fam = f'''App(\n    appid="{candidate_id}",\n    name="{candidate_id}",\n    apptype=FlipperAppType.EXTERNAL,\n    entry_point="{entry}",\n    stack_size=3072,\n    fap_category="Examples",\n)\n'''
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

out = ROOT / "batches/batch_060/train_candidates.jsonl"
out.write_text("".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows))
print(out, len(rows), hashlib.sha256(out.read_bytes()).hexdigest())
