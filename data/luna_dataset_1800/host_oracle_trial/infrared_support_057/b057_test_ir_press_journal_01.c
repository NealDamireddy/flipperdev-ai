#include <infrared.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef struct {
    bool level;
    uint32_t duration;
} Timing;

typedef struct {
    InfraredProtocol protocol;
    uint32_t address;
    uint32_t command;
    uint8_t repeat_count;
} PressRecord;

typedef struct {
    PressRecord records[2];
    size_t count;
    PressRecord current;
    bool current_valid;
} PressJournal;

static bool append_timing(Timing* trace, size_t capacity, size_t* count, bool level, uint32_t duration) {
    if(*count >= capacity) return false;
    trace[*count] = (Timing){.level = level, .duration = duration};
    ++*count;
    return true;
}

static bool append_nec_frame(Timing* trace, size_t capacity, size_t* count, uint8_t command) {
    const uint8_t bytes[4] = {0x10U, 0xEFU, command, (uint8_t)~command};
    if(!append_timing(trace, capacity, count, true, 9000U)) return false;
    if(!append_timing(trace, capacity, count, false, 4500U)) return false;
    for(size_t byte = 0U; byte < 4U; ++byte) {
        for(size_t bit = 0U; bit < 8U; ++bit) {
            const bool one = ((bytes[byte] >> bit) & 1U) != 0U;
            if(!append_timing(trace, capacity, count, true, 560U)) return false;
            if(!append_timing(trace, capacity, count, false, one ? 1690U : 560U)) return false;
        }
    }
    if(!append_timing(trace, capacity, count, true, 560U)) return false;
    return append_timing(trace, capacity, count, false, 110000U);
}

static bool flush_current(PressJournal* journal) {
    if(!journal->current_valid) return true;
    if(journal->count >= (sizeof(journal->records) / sizeof(journal->records[0]))) return false;
    journal->records[journal->count] = journal->current;
    ++journal->count;
    journal->current_valid = false;
    return true;
}

static bool collect_copied_message(PressJournal* journal, const InfraredMessage* message) {
    if(message->protocol != InfraredProtocolNEC) return false;
    if(message->repeat) {
        if(!journal->current_valid) return false;
        if(journal->current.protocol != message->protocol ||
           journal->current.address != message->address ||
           journal->current.command != message->command ||
           journal->current.repeat_count == UINT8_MAX) return false;
        ++journal->current.repeat_count;
        return true;
    }
    if(!flush_current(journal)) return false;
    journal->current = (PressRecord){
        .protocol = message->protocol,
        .address = message->address,
        .command = message->command,
        .repeat_count = 0U,
    };
    journal->current_valid = true;
    return true;
}

int32_t b057_test_ir_press_journal_01_app(void* context) {
    (void)context;
    Timing trace[160];
    size_t trace_count = 0U;
    if(!append_timing(trace, (sizeof(trace) / sizeof(trace[0])), &trace_count, false, 110000U)) return 1;
    if(!append_nec_frame(trace, (sizeof(trace) / sizeof(trace[0])), &trace_count, 0x5AU)) return 2;
    if(!append_timing(trace, (sizeof(trace) / sizeof(trace[0])), &trace_count, true, 9000U)) return 3;
    if(!append_timing(trace, (sizeof(trace) / sizeof(trace[0])), &trace_count, false, 2250U)) return 4;
    if(!append_timing(trace, (sizeof(trace) / sizeof(trace[0])), &trace_count, true, 560U)) return 5;
    if(!append_timing(trace, (sizeof(trace) / sizeof(trace[0])), &trace_count, false, 110000U)) return 6;
    if(!append_nec_frame(trace, (sizeof(trace) / sizeof(trace[0])), &trace_count, 0x24U)) return 7;

    InfraredDecoderHandler* decoder = infrared_alloc_decoder();
    if(!decoder) return 8;
    PressJournal journal = {0};
    for(size_t i = 0U; i < trace_count; ++i) {
        const InfraredMessage* borrowed = infrared_decode(decoder, trace[i].level, trace[i].duration);
        if(borrowed) {
            const InfraredMessage copied = *borrowed;
            if(!collect_copied_message(&journal, &copied)) {
                infrared_free_decoder(decoder);
                return 9;
            }
        }
    }
    infrared_free_decoder(decoder);
    if(!flush_current(&journal) || journal.count != 2U) return 10;
    if(journal.records[0].protocol != InfraredProtocolNEC ||
       journal.records[0].address != 0x10U || journal.records[0].command != 0x5AU ||
       journal.records[0].repeat_count != 1U) return 11;
    if(journal.records[1].protocol != InfraredProtocolNEC ||
       journal.records[1].address != 0x10U || journal.records[1].command != 0x24U ||
       journal.records[1].repeat_count != 0U) return 12;
    return 0;
}
