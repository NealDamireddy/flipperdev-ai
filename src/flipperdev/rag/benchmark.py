"""Step 3 of Milestone 2: Independently Curated 60-Query Retrieval Benchmark & Provenance Evaluator.

Organized into two non-overlapping splits (`dev` = 50 queries, `held_out` = 10 queries) across
four capability categories required by the Milestone 2 specification:
1. ``exact_symbol``: Exact C function, struct, enum, or macro queries.
2. ``nl_api_description``: Natural-language descriptions of firmware capabilities where the
   exact C identifier is NOT given in the query text (tests semantic/lexical vocabulary bridging).
3. ``header_impl_discovery``: Queries asking for both the public declaration header and the
   underlying C implementation or application usage example.
4. ``multi_concept_app_dev``: Multi-subsystem Flipper application architecture, manifest
   configuration, JS SDK, and developer workflow questions.

Also enforces the revised **Firmware Integrity & Provenance Guarantee**:
- 100% provenance completeness (`source_path`, `git_commit`, `start_line`, `end_line`)
- 100% version attribution (`d3f89dfe...` for Momentum, `66613d2b...` for OFW doc backfill)
- Zero unapproved source revisions
- Explicit identification of OFW backfilled documentation (`is_ofw_backfill == True`)
- Zero cross-firmware C/H code substitution (`is_ofw_backfill` must NEVER be C/H code)

Measures **Cold-Start** and **Warm-Query** latency budgets separately for each retrieval stage.
"""

from __future__ import annotations

import argparse
import json
import math
import sqlite3
import statistics
import sys
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Iterable

from pydantic import BaseModel, ConfigDict, Field

from flipperdev.config import load_firmware_pin
from flipperdev.rag.lexical_index import DEFAULT_SQLITE_PATH, LexicalRetriever, RetrievedHit
from flipperdev.rag.structural_chunker import DEFAULT_RAG_DIR


class QueryCategory(str, Enum):
    EXACT_SYMBOL = "exact_symbol"
    NL_API_DESCRIPTION = "nl_api_description"
    HEADER_IMPL_DISCOVERY = "header_impl_discovery"
    MULTI_CONCEPT_APP_DEV = "multi_concept_app_dev"


class BenchmarkQuery(BaseModel):
    """One benchmark query with held-out ground-truth relevance criteria."""

    model_config = ConfigDict(frozen=True)

    query_id: str
    split: str = Field(pattern=r"^(dev|held_out)$")
    category: QueryCategory
    query: str
    relevant_paths: list[str] = Field(min_length=1)
    relevant_symbols: list[str] = Field(default_factory=list)
    require_both_decl_and_impl: bool = False
    allow_ofw_backfill_docs: bool = False


# ---------------------------------------------------------------------------
# Curated 60-Query Benchmark (50 Dev + 10 Held-Out)
# Hand-authored against verified corpus paths; NL queries deliberately avoid
# repeating exact C function identifiers so dense vs. lexical value is tested honestly.
# ---------------------------------------------------------------------------

BENCHMARK_QUERIES: tuple[BenchmarkQuery, ...] = (
    # ======================== Category 1: Exact Symbol (15 dev + 3 held_out) ========================
    BenchmarkQuery(
        query_id="EX_01",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="furi_timer_alloc signature and parameters",
        relevant_paths=["furi/core/timer.h", "furi/core/timer.c"],
        relevant_symbols=["furi_timer_alloc"],
    ),
    BenchmarkQuery(
        query_id="EX_02",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="furi_message_queue_put",
        relevant_paths=["furi/core/message_queue.h", "furi/core/message_queue.c"],
        relevant_symbols=["furi_message_queue_put"],
    ),
    BenchmarkQuery(
        query_id="EX_03",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="furi_mutex_acquire timeout",
        relevant_paths=["furi/core/mutex.h", "furi/core/mutex.c"],
        relevant_symbols=["furi_mutex_acquire"],
    ),
    BenchmarkQuery(
        query_id="EX_04",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="furi_thread_alloc_ex stack size and callback",
        relevant_paths=["furi/core/thread.h", "furi/core/thread.c"],
        relevant_symbols=["furi_thread_alloc_ex"],
    ),
    BenchmarkQuery(
        query_id="EX_05",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="furi_stream_buffer_send",
        relevant_paths=["furi/core/stream_buffer.h", "furi/core/stream_buffer.c"],
        relevant_symbols=["furi_stream_buffer_send"],
    ),
    BenchmarkQuery(
        query_id="EX_06",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="furi_event_loop_subscribe_message_queue",
        relevant_paths=["furi/core/event_loop.h", "furi/core/event_loop.c"],
        relevant_symbols=["furi_event_loop_subscribe_message_queue"],
    ),
    BenchmarkQuery(
        query_id="EX_07",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="furi_hal_gpio_init_simple",
        relevant_paths=["targets/f7/furi_hal/furi_hal_gpio.h", "targets/f7/furi_hal/furi_hal_gpio.c"],
        relevant_symbols=["furi_hal_gpio_init_simple"],
    ),
    BenchmarkQuery(
        query_id="EX_08",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="furi_hal_serial_async_rx_start",
        relevant_paths=["targets/f7/furi_hal/furi_hal_serial.h", "targets/f7/furi_hal/furi_hal_serial.c"],
        relevant_symbols=["furi_hal_serial_async_rx_start"],
    ),
    BenchmarkQuery(
        query_id="EX_09",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="furi_hal_spi_bus_trx",
        relevant_paths=["targets/furi_hal_include/furi_hal_spi.h", "targets/f7/furi_hal/furi_hal_spi.c"],
        relevant_symbols=["furi_hal_spi_bus_trx"],
    ),
    BenchmarkQuery(
        query_id="EX_10",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="furi_hal_i2c_trx",
        relevant_paths=["targets/furi_hal_include/furi_hal_i2c.h", "targets/f7/furi_hal/furi_hal_i2c.c"],
        relevant_symbols=["furi_hal_i2c_trx"],
    ),
    BenchmarkQuery(
        query_id="EX_11",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="furi_hal_subghz_load_custom_preset",
        relevant_paths=["targets/f7/furi_hal/furi_hal_subghz.h", "targets/f7/furi_hal/furi_hal_subghz.c"],
        relevant_symbols=["furi_hal_subghz_load_custom_preset"],
    ),
    BenchmarkQuery(
        query_id="EX_12",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="view_dispatcher_send_custom_event",
        relevant_paths=["applications/services/gui/view_dispatcher.h", "applications/services/gui/view_dispatcher.c"],
        relevant_symbols=["view_dispatcher_send_custom_event"],
    ),
    BenchmarkQuery(
        query_id="EX_13",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="scene_manager_next_scene",
        relevant_paths=["applications/services/gui/scene_manager.h", "applications/services/gui/scene_manager.c"],
        relevant_symbols=["scene_manager_next_scene"],
    ),
    BenchmarkQuery(
        query_id="EX_14",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="flipper_format_file_open_existing",
        relevant_paths=["lib/flipper_format/flipper_format.h", "lib/flipper_format/flipper_format.c"],
        relevant_symbols=["flipper_format_file_open_existing"],
    ),
    BenchmarkQuery(
        query_id="EX_15",
        split="dev",
        category=QueryCategory.EXACT_SYMBOL,
        query="dialog_file_browser_show",
        relevant_paths=["applications/services/dialogs/dialogs.h", "applications/services/dialogs/dialogs_api.c"],
        relevant_symbols=["dialog_file_browser_show"],
    ),
    # Held-out Exact Symbol
    BenchmarkQuery(
        query_id="EX_HO_01",
        split="held_out",
        category=QueryCategory.EXACT_SYMBOL,
        query="nfc_poller_alloc",
        relevant_paths=["lib/nfc/nfc_poller.h", "lib/nfc/nfc_poller.c"],
        relevant_symbols=["nfc_poller_alloc"],
    ),
    BenchmarkQuery(
        query_id="EX_HO_02",
        split="held_out",
        category=QueryCategory.EXACT_SYMBOL,
        query="subghz_tx_rx_worker_start",
        relevant_paths=["lib/subghz/subghz_tx_rx_worker.h", "lib/subghz/subghz_tx_rx_worker.c"],
        relevant_symbols=["subghz_tx_rx_worker_start"],
    ),
    BenchmarkQuery(
        query_id="EX_HO_03",
        split="held_out",
        category=QueryCategory.EXACT_SYMBOL,
        query="bit_buffer_append_bytes",
        relevant_paths=["lib/toolbox/bit_buffer.h", "lib/toolbox/bit_buffer.c"],
        relevant_symbols=["bit_buffer_append_bytes"],
    ),

    # ======================== Category 2: Natural-Language API Description (13 dev + 3 held_out) ========================
    BenchmarkQuery(
        query_id="NL_01",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="schedule a periodic or one-shot software timer callback in Furi OS",
        relevant_paths=["furi/core/timer.h", "furi/core/event_loop_timer.h"],
        relevant_symbols=["furi_timer_alloc", "furi_timer_start"],
    ),
    BenchmarkQuery(
        query_id="NL_02",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="play a sound frequency tone on the internal piezo buzzer speaker",
        relevant_paths=["targets/furi_hal_include/furi_hal_speaker.h", "targets/f7/furi_hal/furi_hal_speaker.c"],
        relevant_symbols=["furi_hal_speaker_start", "furi_hal_speaker_acquire"],
    ),
    BenchmarkQuery(
        query_id="NL_03",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="turn on or pulse the haptic vibration motor",
        relevant_paths=["targets/furi_hal_include/furi_hal_vibro.h", "applications/services/notification/notification_messages.h"],
        relevant_symbols=["furi_hal_vibro_on"],
    ),
    BenchmarkQuery(
        query_id="NL_04",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="set RGB backlight LED color brightness on Flipper hardware",
        relevant_paths=["targets/furi_hal_include/furi_hal_light.h", "targets/f7/furi_hal/furi_hal_light.c"],
        relevant_symbols=["furi_hal_light_set"],
    ),
    BenchmarkQuery(
        query_id="NL_05",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="draw a rounded rectangle frame and text string onto the monochrome display canvas",
        relevant_paths=["applications/services/gui/canvas.h", "applications/services/gui/canvas.c"],
        relevant_symbols=["canvas_draw_rframe", "canvas_draw_str"],
    ),
    BenchmarkQuery(
        query_id="NL_06",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="show an on-screen keyboard so the user can type a text string or filename",
        relevant_paths=["applications/services/gui/modules/text_input.h", "applications/services/gui/modules/text_input.c"],
        relevant_symbols=["text_input_alloc", "text_input_set_result_callback"],
    ),
    BenchmarkQuery(
        query_id="NL_07",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="scrolling menu list with selectable option values on each row for settings screens",
        relevant_paths=["applications/services/gui/modules/variable_item_list.h", "applications/services/gui/modules/variable_item_list.c"],
        relevant_symbols=["variable_item_list_alloc", "variable_item_list_add"],
    ),
    BenchmarkQuery(
        query_id="NL_08",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="edit raw hexadecimal bytes in a GUI view widget",
        relevant_paths=["applications/services/gui/modules/byte_input.h", "applications/services/gui/modules/byte_input.c"],
        relevant_symbols=["byte_input_alloc", "byte_input_set_result_callback"],
    ),
    BenchmarkQuery(
        query_id="NL_09",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="confirmation dialog screen with left center right softkey buttons and icon",
        relevant_paths=["applications/services/gui/modules/dialog_ex.h", "applications/services/gui/modules/dialog_ex.c"],
        relevant_symbols=["dialog_ex_alloc", "dialog_ex_set_result_callback"],
    ),
    BenchmarkQuery(
        query_id="NL_10",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="open a file on the SD card filesystem to read and write raw bytes",
        relevant_paths=["applications/services/storage/storage.h", "applications/services/storage/storage_external_api.c"],
        relevant_symbols=["storage_file_open", "storage_file_alloc"],
    ),
    BenchmarkQuery(
        query_id="NL_11",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="compute a 32-bit CRC checksum over a memory buffer",
        relevant_paths=["lib/toolbox/crc32_calc.h", "lib/toolbox/crc32_calc.c"],
        relevant_symbols=["crc32_calc_buffer"],
    ),
    BenchmarkQuery(
        query_id="NL_12",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="configure external GPIO pin mode pull-up resistor and read digital logic level",
        relevant_paths=["targets/f7/furi_hal/furi_hal_gpio.h", "targets/f7/furi_hal/furi_hal_gpio.c"],
        relevant_symbols=["furi_hal_gpio_init", "furi_hal_gpio_read"],
    ),
    BenchmarkQuery(
        query_id="NL_13",
        split="dev",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="receive and decode infrared remote control signals in the background",
        relevant_paths=["lib/infrared/worker/infrared_worker.h", "lib/infrared/worker/infrared_worker.c"],
        relevant_symbols=["infrared_worker_rx_start", "infrared_worker_alloc"],
    ),
    # Held-out Natural Language
    BenchmarkQuery(
        query_id="NL_HO_01",
        split="held_out",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="temporary popup notification overlay that disappears automatically after a timeout",
        relevant_paths=["applications/services/gui/modules/popup.h", "applications/services/gui/modules/popup.c"],
        relevant_symbols=["popup_alloc", "popup_set_timeout"],
    ),
    BenchmarkQuery(
        query_id="NL_HO_02",
        split="held_out",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="read 125 kHz low frequency RFID tag keyfobs using the worker API",
        relevant_paths=["lib/lfrfid/lfrfid_worker.h", "lib/lfrfid/lfrfid_worker.c"],
        relevant_symbols=["lfrfid_worker_read_start", "lfrfid_worker_alloc"],
    ),
    BenchmarkQuery(
        query_id="NL_HO_03",
        split="held_out",
        category=QueryCategory.NL_API_DESCRIPTION,
        query="read and emulate Dallas 1-Wire iButton contact keys",
        relevant_paths=["lib/ibutton/ibutton_worker.h", "lib/ibutton/ibutton_worker.c"],
        relevant_symbols=["ibutton_worker_read_start", "ibutton_worker_alloc"],
    ),

    # ======================== Category 3: Header & Implementation Discovery (11 dev + 2 held_out) ========================
    BenchmarkQuery(
        query_id="HI_01",
        split="dev",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="header declaration and C implementation of furi_timer_start",
        relevant_paths=["furi/core/timer.h", "furi/core/timer.c"],
        relevant_symbols=["furi_timer_start"],
        require_both_decl_and_impl=True,
    ),
    BenchmarkQuery(
        query_id="HI_02",
        split="dev",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="declaration and implementation of view_dispatcher_switch_to_view",
        relevant_paths=["applications/services/gui/view_dispatcher.h", "applications/services/gui/view_dispatcher.c"],
        relevant_symbols=["view_dispatcher_switch_to_view"],
        require_both_decl_and_impl=True,
    ),
    BenchmarkQuery(
        query_id="HI_03",
        split="dev",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="where is scene_manager_handle_custom_event declared and implemented",
        relevant_paths=["applications/services/gui/scene_manager.h", "applications/services/gui/scene_manager.c"],
        relevant_symbols=["scene_manager_handle_custom_event"],
        require_both_decl_and_impl=True,
    ),
    BenchmarkQuery(
        query_id="HI_04",
        split="dev",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="furi_hal_subghz_rx header prototype and HAL driver implementation",
        relevant_paths=["targets/f7/furi_hal/furi_hal_subghz.h", "targets/f7/furi_hal/furi_hal_subghz.c"],
        relevant_symbols=["furi_hal_subghz_rx"],
        require_both_decl_and_impl=True,
    ),
    BenchmarkQuery(
        query_id="HI_05",
        split="dev",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="furi_hal_serial_init header and UART driver implementation",
        relevant_paths=["targets/f7/furi_hal/furi_hal_serial.h", "targets/f7/furi_hal/furi_hal_serial.c"],
        relevant_symbols=["furi_hal_serial_init"],
        require_both_decl_and_impl=True,
    ),
    BenchmarkQuery(
        query_id="HI_06",
        split="dev",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="submenu_add_item header declaration and submenu.c implementation",
        relevant_paths=["applications/services/gui/modules/submenu.h", "applications/services/gui/modules/submenu.c"],
        relevant_symbols=["submenu_add_item"],
        require_both_decl_and_impl=True,
    ),
    BenchmarkQuery(
        query_id="HI_07",
        split="dev",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="widget_add_string_element header and widget implementation",
        relevant_paths=["applications/services/gui/modules/widget.h", "applications/services/gui/modules/widget.c"],
        relevant_symbols=["widget_add_string_element"],
        require_both_decl_and_impl=True,
    ),
    BenchmarkQuery(
        query_id="HI_08",
        split="dev",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="subghz_worker_alloc header prototype and worker implementation",
        relevant_paths=["lib/subghz/subghz_worker.h", "lib/subghz/subghz_worker.c"],
        relevant_symbols=["subghz_worker_alloc"],
        require_both_decl_and_impl=True,
    ),
    BenchmarkQuery(
        query_id="HI_09",
        split="dev",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="nfc_listener_start declaration in nfc_listener.h and implementation in nfc_listener.c",
        relevant_paths=["lib/nfc/nfc_listener.h", "lib/nfc/nfc_listener.c"],
        relevant_symbols=["nfc_listener_start"],
        require_both_decl_and_impl=True,
    ),
    BenchmarkQuery(
        query_id="HI_10",
        split="dev",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="flipper_format_read_string header and implementation",
        relevant_paths=["lib/flipper_format/flipper_format.h", "lib/flipper_format/flipper_format.c"],
        relevant_symbols=["flipper_format_read_string"],
        require_both_decl_and_impl=True,
    ),
    BenchmarkQuery(
        query_id="HI_11",
        split="dev",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="buffered_file_stream_open header and C implementation",
        relevant_paths=["lib/toolbox/stream/buffered_file_stream.h", "lib/toolbox/stream/buffered_file_stream.c"],
        relevant_symbols=["buffered_file_stream_open"],
        require_both_decl_and_impl=True,
    ),
    # Held-out Header & Implementation Discovery
    BenchmarkQuery(
        query_id="HI_HO_01",
        split="held_out",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="gui_add_view_port declaration in gui.h and implementation in gui.c",
        relevant_paths=["applications/services/gui/gui.h", "applications/services/gui/gui.c"],
        relevant_symbols=["gui_add_view_port"],
        require_both_decl_and_impl=True,
    ),
    BenchmarkQuery(
        query_id="HI_HO_02",
        split="held_out",
        category=QueryCategory.HEADER_IMPL_DISCOVERY,
        query="furi_event_loop_alloc header and implementation",
        relevant_paths=["furi/core/event_loop.h", "furi/core/event_loop.c"],
        relevant_symbols=["furi_event_loop_alloc"],
        require_both_decl_and_impl=True,
    ),

    # ======================== Category 4: Multi-Concept App Development (11 dev + 2 held_out) ========================
    BenchmarkQuery(
        query_id="MC_01",
        split="dev",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="complete working example of a Flipper app using ViewDispatcher and Views",
        relevant_paths=[
            "applications/examples/example_view_dispatcher/example_view_dispatcher.c",
            "applications/examples/example_view_dispatcher/application.fam",
        ],
        relevant_symbols=["example_view_dispatcher_app"],
    ),
    BenchmarkQuery(
        query_id="MC_02",
        split="dev",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="how to write an application.fam manifest for an external FAP app with fap_category and fap_icon",
        relevant_paths=[
            "documentation/AppManifests.md",
            "applications/examples/example_view_dispatcher/application.fam",
        ],
        allow_ofw_backfill_docs=True,
    ),
    BenchmarkQuery(
        query_id="MC_03",
        split="dev",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="example application showing how to use FuriEventLoop with a periodic timer and message queue",
        relevant_paths=[
            "applications/examples/example_event_loop/example_event_loop_timer.c",
            "applications/examples/example_event_loop/example_event_loop_multi.c",
            "furi/core/event_loop.h",
        ],
    ),
    BenchmarkQuery(
        query_id="MC_04",
        split="dev",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="how to read analog voltage with ADC on a GPIO pin in an example Flipper application",
        relevant_paths=[
            "applications/examples/example_adc/example_adc.c",
            "targets/furi_hal_include/furi_hal_adc.h",
        ],
        relevant_symbols=["example_adc_main"],
    ),
    BenchmarkQuery(
        query_id="MC_05",
        split="dev",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="how to transmit a Bluetooth Low Energy BLE beacon payload from a Flipper app",
        relevant_paths=[
            "applications/examples/example_ble_beacon/ble_beacon_app.c",
            "targets/furi_hal_include/furi_hal_bt.h",
        ],
    ),
    BenchmarkQuery(
        query_id="MC_06",
        split="dev",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="how to load and render PNG image assets in a Flipper application",
        relevant_paths=[
            "applications/examples/example_images/example_images.c",
            "applications/examples/example_images/application.fam",
        ],
    ),
    BenchmarkQuery(
        query_id="MC_07",
        split="dev",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="how to open RECORD_GUI and RECORD_NOTIFICATION with furi_record_open and close them on exit",
        relevant_paths=[
            "applications/services/gui/gui.h",
            "applications/services/notification/notification.h",
            "documentation/app_dev/app_dev_furi_api.md",
        ],
        relevant_symbols=["RECORD_GUI", "RECORD_NOTIFICATION"],
        allow_ofw_backfill_docs=True,
    ),
    BenchmarkQuery(
        query_id="MC_08",
        split="dev",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="JavaScript mjs SDK example showing how to control GPIO pins or Sub-GHz from a .js script",
        relevant_paths=[
            "applications/system/js_app/examples/apps/Scripts/Examples/gpio.js",
            "applications/system/js_app/examples/apps/Scripts/Examples/subghz.js",
            "documentation/js/js_builtin.md",
        ],
    ),
    BenchmarkQuery(
        query_id="MC_09",
        split="dev",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="tutorial for building your first Flipper Zero application in C and debugging FAPs with GDB",
        relevant_paths=[
            "documentation/app_dev/app_dev_your_first_app_in_c.md",
            "documentation/app_dev/app_dev_debugging_faps.md",
        ],
        allow_ofw_backfill_docs=True,
    ),
    BenchmarkQuery(
        query_id="MC_10",
        split="dev",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="how to implement a plugin architecture with PluginManager and FalEmbedded in Flipper apps",
        relevant_paths=[
            "applications/examples/example_plugins/example_plugins.c",
            "applications/examples/example_plugins_advanced/example_advanced_plugins.c",
            "applications/examples/example_plugins/application.fam",
        ],
    ),
    BenchmarkQuery(
        query_id="MC_11",
        split="dev",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="FlipperFormat key-value file header specification and reading structured data from SD card",
        relevant_paths=[
            "lib/flipper_format/flipper_format.h",
            "lib/flipper_format/flipper_format.c",
            "applications/examples/example_apps_data/example_apps_data.c",
        ],
        allow_ofw_backfill_docs=True,
    ),
    # Held-out Multi-Concept App Dev
    BenchmarkQuery(
        query_id="MC_HO_01",
        split="held_out",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="example application reading 1-Wire DS18B20 temperature sensor and displaying it on GUI",
        relevant_paths=[
            "applications/examples/example_thermo/example_thermo.c",
            "lib/one_wire/one_wire_host.h",
        ],
    ),
    BenchmarkQuery(
        query_id="MC_HO_02",
        split="held_out",
        category=QueryCategory.MULTI_CONCEPT_APP_DEV,
        query="how to use NumberInput GUI view module to let the user enter an integer value",
        relevant_paths=[
            "applications/examples/example_number_input/example_number_input.c",
            "applications/services/gui/modules/number_input.h",
        ],
    ),
)


# ---------------------------------------------------------------------------
# Scoring, Provenance Verification & Latency Measurement
# ---------------------------------------------------------------------------


def validate_benchmark_queries_against_db(
    con_or_path: sqlite3.Connection | Path | str | LexicalRetriever = DEFAULT_SQLITE_PATH,
    queries: Iterable[BenchmarkQuery] = BENCHMARK_QUERIES,
) -> None:
    """Verify every ground-truth path and symbol across all benchmark queries exists in the indexed corpus."""
    close_after = False
    if isinstance(con_or_path, LexicalRetriever):
        con = con_or_path._conn
    elif isinstance(con_or_path, sqlite3.Connection):
        con = con_or_path
    else:
        p = Path(con_or_path)
        if not p.is_file():
            raise FileNotFoundError(f"SQLite index not found at {p}")
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        close_after = True

    try:
        all_paths = {str(r[0]) for r in con.execute("SELECT DISTINCT source_path FROM chunks")}
        all_symbols = {str(r[0]) for r in con.execute("SELECT DISTINCT symbol FROM chunk_defined_symbols")}
        for (ps,) in con.execute("SELECT DISTINCT primary_symbol FROM chunks WHERE primary_symbol IS NOT NULL"):
            all_symbols.add(str(ps))
        for (djson,) in con.execute("SELECT defined_symbols_json FROM chunks"):
            all_symbols.update(json.loads(djson))

        missing_paths: list[tuple[str, str]] = []
        missing_symbols: list[tuple[str, str]] = []
        for q in queries:
            for rp in q.relevant_paths:
                if rp not in all_paths:
                    missing_paths.append((q.query_id, rp))
            for rs in q.relevant_symbols:
                if rs not in all_symbols:
                    missing_symbols.append((q.query_id, rs))

        if missing_paths or missing_symbols:
            raise AssertionError(
                f"Benchmark ground-truth validation failed: missing_paths={missing_paths}, missing_symbols={missing_symbols}"
            )
    finally:
        if close_after:
            con.close()


def is_hit_relevant(hit: RetrievedHit, q: BenchmarkQuery) -> bool:
    sym_matches = bool(
        hit.primary_symbol in q.relevant_symbols
        or any(s in q.relevant_symbols for s in hit.defined_symbols)
    ) if q.relevant_symbols else True
    path_matches = (hit.source_path in q.relevant_paths) if q.relevant_paths else True

    if q.category is QueryCategory.EXACT_SYMBOL:
        return sym_matches and path_matches

    if q.category is QueryCategory.HEADER_IMPL_DISCOVERY:
        if not (sym_matches and path_matches):
            return False
        if q.require_both_decl_and_impl and q.relevant_paths:
            linked_paths = {hit.source_path}
            for ref in hit.declaration_refs + hit.implementation_refs:
                linked_paths.add(ref.split(":L")[0])
            has_h = any(p.endswith((".h", ".hpp")) and p in q.relevant_paths for p in linked_paths)
            has_c = any(p.endswith((".c", ".cpp")) and p in q.relevant_paths for p in linked_paths)
            return has_h and has_c
        return True

    if hit.source_path in q.relevant_paths:
        return True
    if q.relevant_symbols and sym_matches:
        return True
    return False


_is_hit_relevant = is_hit_relevant


@dataclass
class ProvenanceAuditReport:
    total_hits_checked: int = 0
    provenance_complete_rate: float = 1.0
    version_attribution_rate: float = 1.0
    unapproved_revisions_count: int = 0
    ofw_backfill_hits_count: int = 0
    ofw_backfill_properly_flagged: bool = True
    cross_firmware_code_substitutions: int = 0

    @property
    def passed_all_guarantees(self) -> bool:
        return (
            self.provenance_complete_rate == 1.0
            and self.version_attribution_rate == 1.0
            and self.unapproved_revisions_count == 0
            and self.ofw_backfill_properly_flagged
            and self.cross_firmware_code_substitutions == 0
        )


def audit_hits_provenance(hits: list[RetrievedHit]) -> ProvenanceAuditReport:
    pin = load_firmware_pin()
    approved_commits = {
        "momentum": pin.momentum.git_commit,
        "ofw": pin.ofw.git_commit,
    }
    if not hits:
        return ProvenanceAuditReport()

    complete = 0
    version_ok = 0
    unapproved = 0
    ofw_hits = 0
    ofw_flagged_ok = True
    cross_fw_code = 0

    for h in hits:
        if h.source_path and h.git_commit and h.start_line >= 1 and h.end_line >= h.start_line and h.chunk_id:
            complete += 1
        expected_sha = approved_commits.get(h.repo_key)
        if expected_sha and h.git_commit == expected_sha:
            version_ok += 1
        else:
            unapproved += 1

        if h.repo_key == "ofw" or h.is_ofw_backfill:
            ofw_hits += 1
            if not (h.repo_key == "ofw" and h.is_ofw_backfill):
                ofw_flagged_ok = False
            # OFW backfill is strictly limited to documentation (.md); any C/H code from OFW is a violation.
            if h.source_type != "documentation" or not h.source_path.endswith(".md"):
                cross_fw_code += 1

    n = len(hits)
    return ProvenanceAuditReport(
        total_hits_checked=n,
        provenance_complete_rate=round(complete / n, 6),
        version_attribution_rate=round(version_ok / n, 6),
        unapproved_revisions_count=unapproved,
        ofw_backfill_hits_count=ofw_hits,
        ofw_backfill_properly_flagged=ofw_flagged_ok,
        cross_firmware_code_substitutions=cross_fw_code,
    )


def evaluate_retriever(
    search_fn: Callable[[str, int], list[RetrievedHit]],
    queries: list[BenchmarkQuery] | None = None,
    split: str = "dev",
    top_k: int = 10,
    cold_start_fn: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Evaluate a retrieval function on the benchmark and report per-category metrics, latency, and provenance."""
    all_q = list(queries or BENCHMARK_QUERIES)
    active_queries = [q for q in all_q if split == "all" or q.split == split]
    if not active_queries:
        raise ValueError(f"No queries matched split={split!r}")

    # Measure cold-start initialization + first query latency separately
    cold_start_ms = 0.0
    if cold_start_fn is not None:
        t_cold = time.perf_counter()
        cold_start_fn()
        cold_start_ms = (time.perf_counter() - t_cold) * 1000.0

    t_first = time.perf_counter()
    _ = search_fn(active_queries[0].query, top_k)
    first_query_cold_ms = cold_start_ms + (time.perf_counter() - t_first) * 1000.0

    warm_latencies_ms: list[float] = []
    all_hits: list[RetrievedHit] = []
    per_query_results: list[dict[str, Any]] = []

    for q in active_queries:
        t0 = time.perf_counter()
        hits = search_fn(q.query, top_k)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        warm_latencies_ms.append(elapsed_ms)
        all_hits.extend(hits)

        first_rel_rank: int | None = None
        for idx, h in enumerate(hits, start=1):
            if is_hit_relevant(h, q):
                first_rel_rank = idx
                break

        hit_at_1 = 1.0 if (first_rel_rank is not None and first_rel_rank <= 1) else 0.0
        hit_at_3 = 1.0 if (first_rel_rank is not None and first_rel_rank <= 3) else 0.0
        hit_at_5 = 1.0 if (first_rel_rank is not None and first_rel_rank <= 5) else 0.0
        hit_at_10 = 1.0 if (first_rel_rank is not None and first_rel_rank <= 10) else 0.0
        rr = (1.0 / first_rel_rank) if first_rel_rank is not None else 0.0

        # Path coverage recall@5 and recall@10 (fraction of q.relevant_paths retrieved in top-k
        # OR resolved via Stage 2 declaration_refs / implementation_refs on relevant chunks)
        top5 = hits[:5]
        covered_paths_5: set[str] = set()
        for h in top5:
            if q.category in (QueryCategory.EXACT_SYMBOL, QueryCategory.HEADER_IMPL_DISCOVERY) and q.relevant_symbols:
                if not (h.primary_symbol in q.relevant_symbols or any(s in q.relevant_symbols for s in h.defined_symbols)):
                    continue
            covered_paths_5.add(h.source_path)
            for ref in h.declaration_refs + h.implementation_refs:
                covered_paths_5.add(ref.split(":L")[0])
        matched_paths_5 = sum(1 for rp in q.relevant_paths if rp in covered_paths_5)
        path_coverage_at_5 = matched_paths_5 / len(q.relevant_paths)

        top10 = hits[:10]
        covered_paths_10: set[str] = set()
        for h in top10:
            if q.category in (QueryCategory.EXACT_SYMBOL, QueryCategory.HEADER_IMPL_DISCOVERY) and q.relevant_symbols:
                if not (h.primary_symbol in q.relevant_symbols or any(s in q.relevant_symbols for s in h.defined_symbols)):
                    continue
            covered_paths_10.add(h.source_path)
            for ref in h.declaration_refs + h.implementation_refs:
                covered_paths_10.add(ref.split(":L")[0])
        matched_paths_10 = sum(1 for rp in q.relevant_paths if rp in covered_paths_10)
        path_coverage_at_10 = matched_paths_10 / len(q.relevant_paths)

        # For header_impl_discovery queries, verify whether BOTH declaration (.h) and implementation (.c)
        # were surfaced in Top-5 (either directly as chunks or attached via Stage 2 resolution refs)
        both_decl_and_impl = True
        if q.require_both_decl_and_impl:
            has_h = any(p.endswith((".h", ".hpp")) and p in q.relevant_paths for p in covered_paths_5)
            has_c = any(p.endswith((".c", ".cpp")) and p in q.relevant_paths for p in covered_paths_5)
            both_decl_and_impl = has_h and has_c

        per_query_results.append(
            {
                "query_id": q.query_id,
                "category": q.category.value,
                "query": q.query,
                "first_relevant_rank": first_rel_rank,
                "hit_at_1": hit_at_1,
                "hit_at_3": hit_at_3,
                "hit_at_5": hit_at_5,
                "hit_at_10": hit_at_10,
                "mrr_at_10": rr,
                "path_coverage_at_5": path_coverage_at_5,
                "path_coverage_at_10": path_coverage_at_10,
                "relevant_path_recall_at_5": path_coverage_at_5,
                "relevant_path_recall_at_10": path_coverage_at_10,
                "both_decl_and_impl_at_5": 1.0 if both_decl_and_impl else 0.0,
                "latency_ms": round(elapsed_ms, 3),
                "top3_locations": [h.location_ref for h in hits[:3]],
            }
        )

    def _agg(rows: list[dict[str, Any]]) -> dict[str, float]:
        n = len(rows)
        hr1 = round(sum(r["hit_at_1"] for r in rows) / n, 4)
        hr3 = round(sum(r["hit_at_3"] for r in rows) / n, 4)
        hr5 = round(sum(r["hit_at_5"] for r in rows) / n, 4)
        hr10 = round(sum(r["hit_at_10"] for r in rows) / n, 4)
        pr5 = round(sum(r["path_coverage_at_5"] for r in rows) / n, 4)
        pr10 = round(sum(r["path_coverage_at_10"] for r in rows) / n, 4)
        return {
            "count": n,
            "hit_rate_at_1": hr1,
            "hit_rate_at_3": hr3,
            "hit_rate_at_5": hr5,
            "hit_rate_at_10": hr10,
            "recall_at_1": hr1,
            "recall_at_3": hr3,
            "recall_at_5": hr5,
            "recall_at_10": hr10,
            "mrr_at_10": round(sum(r["mrr_at_10"] for r in rows) / n, 4),
            "relevant_path_recall_at_5": pr5,
            "relevant_path_recall_at_10": pr10,
            "path_coverage_at_5": pr5,
            "both_decl_and_impl_rate_at_5": round(sum(r["both_decl_and_impl_at_5"] for r in rows) / n, 4),
        }

    by_category: dict[str, dict[str, float]] = {}
    for cat in QueryCategory:
        cat_rows = [r for r in per_query_results if r["category"] == cat.value]
        if cat_rows:
            by_category[cat.value] = _agg(cat_rows)

    sorted_lat = sorted(warm_latencies_ms)
    p95_idx = min(int(math.ceil(0.95 * len(sorted_lat))) - 1, len(sorted_lat) - 1)
    prov = audit_hits_provenance(all_hits)

    return {
        "split": split,
        "query_count": len(active_queries),
        "overall": _agg(per_query_results),
        "by_category": by_category,
        "latency_ms": {
            "cold_start_first_query_ms": round(first_query_cold_ms, 2),
            "warm_mean_ms": round(statistics.mean(warm_latencies_ms), 2),
            "warm_median_ms": round(statistics.median(warm_latencies_ms), 2),
            "warm_p95_ms": round(sorted_lat[p95_idx], 2),
            "warm_max_ms": round(max(warm_latencies_ms), 2),
        },
        "firmware_integrity": {
            "passed_all_guarantees": prov.passed_all_guarantees,
            "provenance_complete_rate": prov.provenance_complete_rate,
            "version_attribution_rate": prov.version_attribution_rate,
            "unapproved_revisions_count": prov.unapproved_revisions_count,
            "ofw_backfill_hits_count": prov.ofw_backfill_hits_count,
            "ofw_backfill_properly_flagged": prov.ofw_backfill_properly_flagged,
            "cross_firmware_code_substitutions": prov.cross_firmware_code_substitutions,
        },
        "misses_at_5": [r for r in per_query_results if r["hit_at_5"] == 0.0],
        "per_query": per_query_results,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run the Milestone 2 lexical retrieval baseline benchmark.")
    ap.add_argument("--db-path", type=Path, default=DEFAULT_SQLITE_PATH)
    ap.add_argument("--split", choices=["dev", "held_out", "all"], default="dev")
    ap.add_argument("--out", type=Path, default=DEFAULT_RAG_DIR / "lexical_baseline_eval.json")
    args = ap.parse_args(argv)

    ret = LexicalRetriever(args.db_path)
    try:
        validate_benchmark_queries_against_db(ret)
        report: dict[str, Any] = {}
        for mode in ("exact", "bm25", "lexical_plus_exact"):
            holder: dict[str, LexicalRetriever | None] = {"ret": None}

            def _cold_open(m: str = mode) -> None:
                holder["ret"] = LexicalRetriever(args.db_path)

            try:
                res = evaluate_retriever(
                    lambda q, k, m=mode: (holder["ret"] or ret).search(q, top_k=k, mode=m),
                    split=args.split,
                    cold_start_fn=_cold_open,
                )
            finally:
                if holder["ret"] is not None:
                    holder["ret"].close()
            report[mode] = {
                "overall": res["overall"],
                "by_category": res["by_category"],
                "latency_ms": res["latency_ms"],
                "firmware_integrity": res["firmware_integrity"],
                "misses_at_5": res["misses_at_5"],
            }
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2))
    finally:
        ret.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
