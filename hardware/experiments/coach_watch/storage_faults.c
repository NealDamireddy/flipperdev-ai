// Host-only storage doubles for the selected production handlers.
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define SAVE_DIR "/ext/apps_data/hw_verify_coach_failure"
#define MAX_SPLITS 40
#define FURI_LOG_E(tag, message) ((void)(message))

typedef enum { Idle, Running, Stopped } RunState;
typedef enum { PageTimer, PageHistory } Page;
typedef enum {
    InputKeyOk, InputKeyRight, InputKeyUp, InputKeyDown, InputKeyBack, InputKeyLeft
} InputKey;
typedef struct {
    unsigned year, month, day, hour, minute, second;
} DateTime;
typedef struct {
    RunState run;
    Page page;
    bool app_running;
    bool unsaved;
    bool save_failed;
    uint32_t t_start, t_acc;
    uint32_t splits[MAX_SPLITS];
    uint8_t split_n;
    void* storage;
} CoachWatch;
typedef struct {
    bool attempted;
    bool opened;
} File;
typedef enum {
    Success, FailOpen, ShortWrite, FailClose, SameSecond, FailCleanup,
} Fault;

enum { FSAM_WRITE, FSOM_CREATE_NEW, FSE_OK, FSE_IO };
static Fault fault;
static File file;
static unsigned writes, closes, removals;
static uint32_t tick = 1000;

static void reset_fixture(Fault new_fault) {
    fault = new_fault;
    writes = closes = removals = 0;
    file = (File){0};
}

static File* storage_file_alloc(void* storage) {
    (void)storage;
    assert(!file.attempted);
    return &file;
}

static bool storage_file_open(File* f, const char* path, int access, int mode) {
    assert(strcmp(path, SAVE_DIR "/20261104_120000.txt") == 0);
    assert(access == FSAM_WRITE && mode == FSOM_CREATE_NEW);
    f->attempted = true;
    return f->opened = fault != FailOpen && fault != SameSecond;
}

static size_t storage_file_write(File* f, const char* line, size_t length) {
    assert(f->opened && length == strlen(line));
    ++writes;
    return fault == ShortWrite && writes == 2 ? length - 1 : length;
}

static bool storage_file_close(File* f) {
    assert(f->attempted);
    ++closes;
    f->attempted = f->opened = false;
    return fault != FailClose && fault != FailCleanup;
}

static void storage_file_free(File* f) {
    assert(!f->attempted && !f->opened);
}

static int storage_common_remove(void* storage, const char* path) {
    (void)storage;
    assert(!file.opened && strcmp(path, SAVE_DIR "/20261104_120000.txt") == 0);
    ++removals;
    return fault == FailCleanup ? FSE_IO : FSE_OK;
}

static uint32_t furi_get_tick(void) {
    return tick;
}

static uint32_t elapsed_ms(const CoachWatch* app) {
    return app->run == Running ? app->t_acc + tick - app->t_start : app->t_acc;
}

static void fmt_ms(uint32_t ms, char* out, size_t size) {
    snprintf(out, size, "%u", (unsigned)ms);
}

static void furi_hal_rtc_get_datetime(DateTime* dt) {
    *dt = (DateTime){2026, 11, 4, 12, 0, 0};
}

static void open_history(CoachWatch* app) {
    app->page = PageHistory;
}

static void ensure_dir(CoachWatch* app) {
    (void)app;
}

static void beep(CoachWatch* app) {
    (void)app;
}

static void log_state(const CoachWatch* app, const char* state) {
    (void)app;
    (void)state;
}

/* APP_HANDLERS */

static CoachWatch stopped_session(void) {
    return (CoachWatch){
        .run = Stopped, .page = PageTimer, .app_running = true, .unsaved = true,
        .t_acc = 900, .splits = {600}, .split_n = 1,
    };
}

static void assert_retained(const CoachWatch* app) {
    assert(app->run == Stopped && app->t_acc == 900);
    assert(app->split_n == 1 && app->splits[0] == 600);
    assert(app->unsaved && app->save_failed && app->app_running);
}

int main(void) {
    for(Fault f = FailOpen; f <= FailCleanup; ++f) {
        CoachWatch app = stopped_session();
        reset_fixture(f);
        handle_timer(&app, InputKeyOk);
        assert_retained(&app);
        assert(closes == 1);
        assert(removals == (unsigned)(f != FailOpen && f != SameSecond));
        if(f == ShortWrite) assert(writes == 2);

        reset_fixture(f);
        handle_timer(&app, InputKeyBack);
        assert_retained(&app);
        assert(closes == 1);

        reset_fixture(Success);
        handle_timer(&app, InputKeyBack);
        assert(!app.app_running && !app.unsaved && !app.save_failed);
        assert(writes == 3 && closes == 1 && removals == 0);
    }

    CoachWatch app = stopped_session();
    reset_fixture(Success);
    handle_timer(&app, InputKeyOk);
    assert(app.run == Idle && app.t_acc == 0 && app.split_n == 0);
    assert(!app.unsaved && !app.save_failed && app.app_running);
    assert(writes == 3 && closes == 1 && removals == 0);

    app = (CoachWatch){.run = Running, .app_running = true, .t_start = 990};
    reset_fixture(FailOpen);
    handle_timer(&app, InputKeyBack);
    assert(!app.app_running && closes == 0);

    app = (CoachWatch){.run = Running, .app_running = true, .t_start = 900};
    save_and_exit(&app);
    assert(app.app_running && app.run == Running && app.t_start == 900 && app.save_failed);
    assert(closes == 1);
}
