#include <furi.h>
#include <furi/core/string.h>

static bool label_prefix(const FuriString* input, size_t limit, FuriString* output) {
    FuriStringUTF8State state = FuriStringUTF8StateStarting;
    FuriStringUnicodeValue value = 0U;
    size_t chars = 0U, prefix_bytes = 0U;
    size_t n = furi_string_size(input);
    for(size_t i = 0; i < n; i++) {
        furi_string_utf8_decode(furi_string_get_char(input, i), &state, &value);
        if(state == FuriStringUTF8StateError) return false;
        if(state == FuriStringUTF8StateStarting) {
            chars++;
            if(chars <= limit) prefix_bytes = i + 1U;
        }
    }
    if(state != FuriStringUTF8StateStarting) return false;
    if(chars <= limit) { furi_string_set((FuriString*)output, (FuriString*)input); return true; }
    furi_string_set_n((FuriString*)output, input, 0U, prefix_bytes);
    furi_string_utf8_push((FuriString*)output, 0x2026U);
    return true;
}


static bool label_page(const FuriString* input,size_t byte_offset,size_t max_codepoints,FuriString* output,size_t* next_offset,bool* more) {
    if(!input || !output || !next_offset || !more || max_codepoints==0U) return false;
    const size_t size=furi_string_size(input); if(byte_offset>size) return false;
    FuriStringUTF8State state=FuriStringUTF8StateStarting;
    FuriStringUnicodeValue value=0U; bool boundary=(byte_offset==0U); size_t seen=0U,end=byte_offset;
    for(size_t i=0U;i<size;i++) {
        if(i==byte_offset && state==FuriStringUTF8StateStarting) boundary=true;
        furi_string_utf8_decode(furi_string_get_char(input,i),&state,&value);
        if(state==FuriStringUTF8StateError) return false;
        if(state==FuriStringUTF8StateStarting) {
            const size_t after=i+1U; if(after==byte_offset) boundary=true;
            if(after>byte_offset && seen<max_codepoints) { seen++; end=after; }
        }
    }
    if(state!=FuriStringUTF8StateStarting) return false;
    if(byte_offset==size) boundary=true;
    if(!boundary) return false;
    if(byte_offset==size) end=size;
    FuriString* staged=furi_string_alloc();
    furi_string_set_n(staged,(FuriString*)input,byte_offset,end-byte_offset);
    furi_string_set(output,staged); furi_string_free(staged);
    *next_offset=end; *more=end<size; return true;
}

int32_t b024_train_string_01_app(void* p) {
    UNUSED(p);
    FuriString* source = furi_string_alloc_set_str("Alárm-49");
    FuriString* result = furi_string_alloc_set_str("prior");
    furi_check(label_prefix(source, 6U, result));
    furi_check(furi_string_equal_str(result, "Alárm-…"));
    furi_check(furi_string_utf8_length(result) == 7U);

    FuriString* page=furi_string_alloc_set_str("prior"); FuriString* joined=furi_string_alloc();
    size_t next=999U; bool more=false;
    furi_check(label_page(source,0U,3U,page,&next,&more));
    furi_check(furi_string_equal_str(page,"Alá") && next==4U && more);
    furi_string_cat(joined,furi_string_get_cstr(page));
    furi_check(label_page(source,next,3U,page,&next,&more));
    furi_check(furi_string_equal_str(page,"rm-") && next==7U && more);
    furi_string_cat(joined,furi_string_get_cstr(page));
    furi_check(label_page(source,next,3U,page,&next,&more));
    furi_check(furi_string_equal_str(page,"49") && next==9U && !more);
    furi_string_cat(joined,furi_string_get_cstr(page));
    furi_check(furi_string_equal(joined,source));
    furi_string_set_str(page,"keep"); next=777U; more=false;
    furi_check(!label_page(source,3U,3U,page,&next,&more));
    furi_check(furi_string_equal_str(page,"keep") && next==777U && !more);
    furi_check(!label_page(source,0U,0U,page,&next,&more));
    furi_check(furi_string_equal_str(page,"keep") && next==777U);
    const char incomplete_bytes[] = {'A', (char)0xC3, '\0'};
    furi_string_set_str(source, incomplete_bytes);
    furi_check(!label_prefix(source, 6U, result));
    furi_check(furi_string_equal_str(result, "Alárm-…"));
    next=777U; more=false;
    furi_check(!label_page(source,0U,3U,page,&next,&more));
    furi_check(furi_string_equal_str(page,"keep") && next==777U && !more);
    furi_string_free(joined); furi_string_free(page);
    furi_string_free(result); furi_string_free(source);
    return 0;
}
