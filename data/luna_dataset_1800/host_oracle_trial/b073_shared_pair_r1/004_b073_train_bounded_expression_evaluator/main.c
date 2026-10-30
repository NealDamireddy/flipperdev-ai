#include <furi.h>
#include <lib/toolbox/strint.h>
#include <stdint.h>
#include <limits.h>
#include <string.h>

typedef struct { const char* text; size_t position; size_t length; uint8_t depth; } ExprParser;
static void skip_spaces(ExprParser* parser) {
    while(parser->position<parser->length && (parser->text[parser->position]==' ' || parser->text[parser->position]=='\t')) { parser->position++; }
}
static bool parse_expression(ExprParser* parser,int32_t* value);
static bool parse_factor(ExprParser* parser,int32_t* value) {
    skip_spaces(parser);
    if(parser->position>=parser->length) { return false; }
    if(parser->text[parser->position]=='(') {
        if(parser->depth>=8U) { return false; }
        parser->position++;
        parser->depth++;
        bool ok=parse_expression(parser,value);
        parser->depth--;
        skip_spaces(parser);
        if(!ok || parser->position>=parser->length || parser->text[parser->position]!=')') { return false; }
        parser->position++;
        return true;
    }
    size_t start=parser->position;
    while(parser->position<parser->length && parser->text[parser->position]>='0' && parser->text[parser->position]<='9') { parser->position++; }
    if(parser->position==start) { return false; }
    size_t token_len=parser->position-start;
    if(token_len>=12U) { return false; }
    char token[12];
    memcpy(token,parser->text+start,token_len);
    token[token_len]='\0';
    char* end=NULL;
    int32_t parsed=0;
    if(strint_to_int32(token,&end,&parsed,10U)!=StrintParseNoError || !end || *end!='\0') { return false; }
    *value=parsed;
    return true;
}
static bool checked_result(int64_t result,int32_t* value) {
    if(result<INT32_MIN || result>INT32_MAX) { return false; }
    *value=(int32_t)result;
    return true;
}
static bool parse_term(ExprParser* parser,int32_t* value) {
    if(!parse_factor(parser,value)) { return false; }
    for(;;) {
        skip_spaces(parser);
        if(parser->position>=parser->length || (parser->text[parser->position]!='*' && parser->text[parser->position]!='/')) { return true; }
        char op=parser->text[parser->position++];
        int32_t right=0;
        if(!parse_factor(parser,&right)) { return false; }
        if(op=='/' && right==0) { return false; }
        int64_t result=(op=='*')?((int64_t)*value*(int64_t)right):((int64_t)*value/(int64_t)right);
        if(!checked_result(result,value)) { return false; }
    }
}
static bool parse_expression(ExprParser* parser,int32_t* value) {
    if(!parse_term(parser,value)) { return false; }
    for(;;) {
        skip_spaces(parser);
        if(parser->position>=parser->length || (parser->text[parser->position]!='+' && parser->text[parser->position]!='-')) { return true; }
        char op=parser->text[parser->position++];
        int32_t right=0;
        if(!parse_term(parser,&right)) { return false; }
        int64_t result=(op=='+')?((int64_t)*value+(int64_t)right):((int64_t)*value-(int64_t)right);
        if(!checked_result(result,value)) { return false; }
    }
}
static bool evaluate_expression(const char* text,int32_t* output) {
    if(!text || !output) { return false; }
    size_t length=strlen(text);
    if(length==0U || length>64U) { return false; }
    ExprParser parser={.text=text,.position=0U,.length=length,.depth=0U};
    int32_t staged=0;
    if(!parse_expression(&parser,&staged)) { return false; }
    skip_spaces(&parser);
    if(parser.position!=parser.length) { return false; }
    *output=staged;
    return true;
}
int32_t b073_expression_eval_app(void* p) {
    UNUSED(p);
    int32_t value=-777;
    furi_check(evaluate_expression("2 + 3 * 4",&value) && value==14);
    furi_check(evaluate_expression("(20-8)/3",&value) && value==4);
    furi_check(evaluate_expression("1-9/2",&value) && value==-3);
    const char* invalid[]={"1+","7/(3-3)","2147483647+1","2**3","(1+2","1+2)","999999999999"};
    for(size_t i=0U;i<sizeof(invalid)/sizeof(invalid[0]);i++) {
        value=12345;
        furi_check(!evaluate_expression(invalid[i],&value));
        furi_check(value==12345);
    }
    return 0;
}
