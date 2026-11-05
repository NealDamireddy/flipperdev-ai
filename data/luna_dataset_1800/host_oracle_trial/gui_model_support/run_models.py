#!/usr/bin/env python3
"""Compile exact pure GUI-model fragments extracted from frozen candidate C answers."""
import argparse, hashlib, json, re, shutil, subprocess, sys
from pathlib import Path

ROOT=Path.cwd()
TRIAL=ROOT/'data/luna_dataset_1800/host_oracle_trial/gui_model_support'
FW=ROOT/'Momentum-Firmware'
parser=argparse.ArgumentParser()
parser.add_argument('--output', required=True, help='new output directory; existing paths are refused')
args=parser.parse_args()
OUT=Path(args.output).expanduser().resolve()
COMMIT='d3f89dfe2ef6b01839201598e9be1590cba80322'
if OUT.exists():
    raise SystemExit(f'refusing existing output directory: {OUT}')
OUT.mkdir(parents=True)

def sha(data): return hashlib.sha256(data if isinstance(data,bytes) else data.encode()).hexdigest()
def find_typedef(src, name):
    pat=re.compile(r'typedef\s+(?:struct|enum)\s*\{')
    for m in pat.finditer(src):
        brace=m.end()-1; depth=0; close=None
        for i in range(brace,len(src)):
            if src[i]=='{': depth+=1
            elif src[i]=='}':
                depth-=1
                if depth==0: close=i; break
        if close is None: continue
        tail=re.match(r'\s*'+re.escape(name)+r'\s*;',src[close+1:])
        if tail:
            end=close+1+tail.end()
            start=src.rfind('typedef',0,m.start()+len('typedef'))
            return src[start:end],start,end
    raise ValueError(f'typedef not found: {name}')
def find_define(src, name):
    m=re.search(r'^#define\s+'+re.escape(name)+r'[^\n]*',src,re.M)
    if not m: raise ValueError(f'define not found: {name}')
    return m.group(0),m.start(),m.end()
def find_array(src,name):
    m=re.search(r'^static\s+const\s+[^;\n]+\b'+re.escape(name)+r'\s*\[[^\]]*\]\s*=\s*\{',src,re.M)
    if not m: raise ValueError(f'array not found: {name}')
    end=src.find('};',m.start())
    if end<0: raise ValueError(f'array terminator not found: {name}')
    return src[m.start():end+2],m.start(),end+2
def find_func(src,name):
    m=re.search(r'\b'+re.escape(name)+r'\s*\(',src)
    if not m: raise ValueError(f'function not found: {name}')
    start=src.rfind('\n',0,m.start())+1
    brace=src.find('{',m.end())
    if brace<0: raise ValueError(f'function body not found: {name}')
    depth=0; end=None
    for i in range(brace,len(src)):
        if src[i]=='{': depth+=1
        elif src[i]=='}':
            depth-=1
            if depth==0: end=i+1; break
    if end is None: raise ValueError(f'unclosed body: {name}')
    return src[start:end],start,end
def line_range(src,start,end):
    return [src.count('\n',0,start)+1,src.count('\n',0,end)+1]

# Copy only the exact enum/event typedefs from the pinned public input headers.
key_path='targets/f7/furi_hal/furi_hal_resources.h'
type_path='applications/services/input/input.h'
key_src=(FW/key_path).read_text(); input_src=(FW/type_path).read_text()
key_def,key_start,key_end=find_typedef(key_src,'InputKey')
type_def,type_start,type_end=find_typedef(input_src,'InputType')
event_def,event_start,event_end=find_typedef(input_src,'InputEvent')
ascii_def,ascii_start,ascii_end=find_typedef(input_src,'AsciiEvent')
header=(FW/key_path).read_bytes(); input_header=(FW/type_path).read_bytes()
base='''#include <assert.h>\n#include <stdbool.h>\n#include <stdint.h>\n#include <stdio.h>\n#include <string.h>\ntypedef struct FuriMessageQueue FuriMessageQueue;\ntypedef struct FuriMutex FuriMutex;\n'''+key_def+'\n'+type_def+'\n'+event_def+'\n'+ascii_def+'\n'

specs=[
 ('b084_histogram','data/luna_dataset_1800/batches/batch_084/train_candidates_revision2.jsonl','b084_train_canvas_histogram_bin_inspector',
  ['VALUE_COUNT','FINE_BINS','MIN_VALUE'],['HistogramApp'],['values','widths'],['bin_count','count_values','fine_mask_for_bin','process_input'],r'''
int main(void) {
 HistogramApp a={0}; bool running=true;
 assert(count_values(0U,4U)==1U && count_values(1U,4U)==2U && count_values(7U,4U)==3U);
 for(unsigned i=0;i<2;i++){ InputEvent e={.key=InputKeyUp,.type=InputTypeShort}; process_input(&a,&e,&running); }
 assert(a.resolution_index==2U && a.selected_bin==0U);
 InputEvent right={.key=InputKeyRight,.type=InputTypeShort}; process_input(&a,&right,&running);
 assert(a.selected_bin==1U && count_values(a.selected_bin,widths[a.resolution_index])==15U);
 for(unsigned i=0;i<2;i++){ InputEvent e={.key=InputKeyDown,.type=InputTypeShort}; process_input(&a,&e,&running); }
 assert(a.resolution_index==0U && a.selected_bin==4U && count_values(4U,4U)==4U);
 InputEvent ok={.key=InputKeyOk,.type=InputTypeShort}; process_input(&a,&ok,&running);
 assert(a.watched_fine_bins==(uint8_t)(1U<<4));
 InputEvent up={.key=InputKeyUp,.type=InputTypeShort}; process_input(&a,&up,&running);
 assert(a.selected_bin==2U && (a.watched_fine_bins & 0x30U)==0x10U);
 InputEvent back={.key=InputKeyBack,.type=InputTypeShort}; process_input(&a,&back,&running);
 assert(a.watched_fine_bins==0U);
 return 0;
}
'''),
 ('b084_byte_editor','data/luna_dataset_1800/batches/batch_084/train_candidates_revision2.jsonl','b084_train_canvas_byte_window_transactional_editor',
  ['RECORD_BYTES','VISIBLE_BYTES'],['EditStatus','ByteEditorApp'],[],['update_window','edit_nibble','commit_draft','process_input'],r'''
static void send(ByteEditorApp* a, InputKey k, InputType t) { InputEvent e={.key=k,.type=t}; bool running=true; process_input(a,&e,&running); assert(running); }
int main(void) {
 ByteEditorApp a={.committed={0xA6U,0x21U,0x04U,0x80U,0x01U,0x03U,0x05U,0x22U,0x00U,0x32U,0x64U,0x00U,0x11U,0x70U,0x08U,0x5CU}};
 memcpy(a.draft,a.committed,sizeof(a.draft));
 for(unsigned i=0;i<3;i++) send(&a,InputKeyRight,InputTypeShort);
 send(&a,InputKeyUp,InputTypeShort); assert(a.draft[1]==0x22U);
 send(&a,InputKeyOk,InputTypeShort); assert(a.committed[1]==0x22U && a.status==EditCommitted);
 for(unsigned i=0;i<9;i++) send(&a,InputKeyRight,InputTypeShort);
 send(&a,InputKeyUp,InputTypeShort); assert(a.cursor_nibble==12U && a.draft[6]==0x15U);
 send(&a,InputKeyOk,InputTypeShort); assert(a.status==EditBadFlags && a.committed[6]==0x05U);
 send(&a,InputKeyBack,InputTypeShort); assert(a.draft[6]==0x05U);
 for(unsigned i=0;i<12;i++) send(&a,InputKeyLeft,InputTypeShort);
 send(&a,InputKeyUp,InputTypeShort); assert(a.draft[0]==0xB6U);
 send(&a,InputKeyOk,InputTypeShort); assert(a.status==EditBadHeader && a.committed[0]==0xA6U);
 return 0;
}
'''),
 ('b086_dashboard','data/luna_dataset_1800/batches/batch_086/train_candidates.jsonl','b086_train_canvas_multichannel_threshold_dashboard',
  ['CHANNEL_COUNT'],['DashboardApp'],['default_low','default_high'],['adjust_endpoint','process_input'],r'''
static void send(DashboardApp* a, InputKey k) { InputEvent e={.key=k,.type=InputTypeShort}; bool running=true; process_input(a,&e,&running); assert(running); }
int main(void) {
 DashboardApp a={.low={20U,30U,10U},.high={70U,80U,60U}};
 send(&a,InputKeyUp); send(&a,InputKeyOk); send(&a,InputKeyDown);
 assert(a.low[0]==25U && a.high[0]==65U && a.focus_high[0]);
 send(&a,InputKeyRight); assert(a.page==1U && a.low[1]==30U && a.high[1]==80U && !a.focus_high[1]);
 send(&a,InputKeyLeft); assert(a.page==0U && a.low[0]==25U && a.high[0]==65U && a.focus_high[0]);
 for(unsigned i=0;i<30;i++) send(&a,InputKeyUp);
 assert(a.high[0]==100U && a.high[0]>=a.low[0]+5U);
 return 0;
}
'''),
 ('b086_polygon','data/luna_dataset_1800/batches/batch_086/train_candidates.jsonl','b086_train_canvas_bounded_polygon_editor',
  ['POINT_CAPACITY','POINT_MINIMUM'],['Point','PolygonApp'],[],['insert_midpoint','delete_selected','process_input'],r'''
static void send(PolygonApp* a, InputKey k, InputType t) { InputEvent e={.key=k,.type=t}; bool running=true; process_input(a,&e,&running); assert(running); }
int main(void) {
 PolygonApp a={.points={{10U,20U},{50U,20U},{30U,70U}},.count=3U};
 send(&a,InputKeyOk,InputTypeLong);
 assert(a.count==4U && a.selected==1U && a.points[1].x==30U && a.points[1].y==20U);
 send(&a,InputKeyUp,InputTypeShort); assert(a.points[1].y==25U);
 for(unsigned i=0;i<8;i++) send(&a,InputKeyOk,InputTypeLong);
 assert(a.count==POINT_CAPACITY);
 send(&a,InputKeyOk,InputTypeLong); assert(a.count==POINT_CAPACITY);
 for(unsigned i=0;i<10;i++) send(&a,InputKeyBack,InputTypeShort);
 assert(a.count==POINT_MINIMUM && a.selected<POINT_MINIMUM);
 send(&a,InputKeyBack,InputTypeShort); assert(a.count==POINT_MINIMUM);
 return 0;
}
'''),
 ('b086_virtual_list','data/luna_dataset_1800/batches/batch_086/train_candidates.jsonl','b086_train_canvas_virtual_list_stable_mutations',
  ['ITEM_CAPACITY','VISIBLE_ROWS'],['VirtualListApp'],[],['keep_selection_visible','insert_after_selection','delete_selection','process_input'],r'''
static void send(VirtualListApp* a, InputKey k) { InputEvent e={.key=k,.type=InputTypeShort}; bool running=true; process_input(a,&e,&running); assert(running); }
int main(void) {
 VirtualListApp a={.ids={10U,20U,30U,40U},.next_id=41U,.count=4U};
 send(&a,InputKeyDown); assert(a.ids[a.selected]==20U);
 send(&a,InputKeyOk); assert(a.ids[a.selected]==20U && a.ids[2]==41U);
 send(&a,InputKeyBack); assert(a.ids[a.selected]==41U && a.count==4U);
 a=(VirtualListApp){.ids={10U,20U,30U,40U},.next_id=41U,.count=4U};
 for(unsigned i=0;i<6;i++) send(&a,InputKeyOk);
 assert(a.count==ITEM_CAPACITY && a.ids[0]==10U && a.ids[6]==41U);
 for(unsigned i=0;i<6;i++) send(&a,InputKeyDown);
 assert(a.selected==6U && a.ids[a.selected]==41U && a.first_visible==2U);
 send(&a,InputKeyOk); assert(a.count==ITEM_CAPACITY && a.ids[a.selected]==41U);
 send(&a,InputKeyBack); assert(a.count==9U && a.ids[a.selected]==20U);
 return 0;
}
'''),
 ('b088_path_preview','data/luna_dataset_1800/batches/batch_088/train_candidates_revision2.jsonl','b088_train_canvas_obstacle_grid_bfs_preview',
  ['MAP_WIDTH','MAP_HEIGHT','CELL_COUNT'],['PathApp'],['walls'],['is_wall','shortest_path','process_input'],r'''
int main(void) {
 PathApp a={.goal_x=9U,.goal_y=7U}; uint8_t d=0U; uint16_t route[MAP_HEIGHT];
 assert(shortest_path(9U,7U,route,&d) && d==16U);
 assert((route[0]&1U)!=0U && (route[7]&(1U<<9))!=0U);
 assert(!shortest_path(5U,1U,route,&d));
 bool running=true; InputEvent right={.key=InputKeyRight,.type=InputTypeShort}; process_input(&a,&right,&running);
 assert(a.goal_x==9U && !a.route_valid);
 InputEvent ok={.key=InputKeyOk,.type=InputTypeShort}; process_input(&a,&ok,&running);
 assert(a.route_valid && a.distance==16U);
 return 0;
}
'''),
 ('b088_calibration_curve','data/luna_dataset_1800/batches/batch_088/train_candidates_revision2.jsonl','b088_train_canvas_ordered_calibration_curve',
  ['CURVE_POINTS'],['CurvePoint','CurveApp'],[],['interpolate','process_input'],r'''
int main(void) {
 CurveApp a={.points={{10U,20U},{35U,45U},{65U,55U},{90U,80U}}};
 assert(interpolate(a.points,0U)==20U && interpolate(a.points,20U)==30U && interpolate(a.points,50U)==50U && interpolate(a.points,80U)==70U && interpolate(a.points,100U)==80U);
 bool running=true; InputEvent ok={.key=InputKeyOk,.type=InputTypeShort}; process_input(&a,&ok,&running);
 InputEvent left={.key=InputKeyLeft,.type=InputTypeShort};
 for(unsigned i=0;i<5;i++) process_input(&a,&left,&running);
 assert(a.selected==1U && a.points[1].x==15U && a.points[1].x-a.points[0].x==5U);
 process_input(&a,&left,&running); assert(a.points[1].x==15U);
 return 0;
}
'''),
 ('b088_bitmap','data/luna_dataset_1800/batches/batch_088/train_candidates_revision2.jsonl','b088_train_canvas_bitmap_transform_undo',
  ['BITMAP_SIDE'],['BitmapApp'],[],['save_undo','transform_bitmap','process_input'],r'''
int main(void) {
 BitmapApp a={.bitmap={0x18U,0x18U,0x18U,0x7EU,0xFFU,0x7EU,0x3CU,0x18U}};
 uint8_t rotated[BITMAP_SIDE]; transform_bitmap(a.bitmap,rotated,true);
 const uint8_t expected[BITMAP_SIDE]={0x08U,0x1CU,0x1EU,0xFFU,0xFFU,0x1EU,0x1CU,0x08U};
 assert(memcmp(rotated,expected,sizeof(expected))==0);
 bool running=true; InputEvent rotate={.key=InputKeyOk,.type=InputTypeLong}; process_input(&a,&rotate,&running);
 assert(memcmp(a.bitmap,expected,sizeof(expected))==0 && a.undo_valid);
 InputEvent undo={.key=InputKeyBack,.type=InputTypeShort}; process_input(&a,&undo,&running);
 const uint8_t original[BITMAP_SIDE]={0x18U,0x18U,0x18U,0x7EU,0xFFU,0x7EU,0x3CU,0x18U};
 assert(memcmp(a.bitmap,original,sizeof(original))==0 && !a.undo_valid);
 InputEvent toggle={.key=InputKeyOk,.type=InputTypeShort}; process_input(&a,&toggle,&running);
 assert(a.bitmap[0]==0x19U); process_input(&a,&undo,&running); assert(a.bitmap[0]==0x18U);
 return 0;
}
'''),
 ('b090_timeline','data/luna_dataset_1800/batches/batch_090/train_candidates.jsonl','b090_train_canvas_undoable_timeline_segments',
  ['SEGMENT_CAPACITY','TOTAL_DURATION'],['Segment','TimelineApp'],[],['save_undo','undo_last','timeline_total','split_selected','reorder_selected','merge_selected','process_input'],r'''
static void send(TimelineApp* a, InputKey k, InputType t) { InputEvent e={.key=k,.type=t}; bool running=true; process_input(a,&e,&running); assert(running); }
int main(void) {
 TimelineApp a={.segments={{1U,10U},{2U,20U},{3U,30U}},.count=3U,.next_id=4U};
 send(&a,InputKeyDown,InputTypeShort); assert(a.selected==1U);
 send(&a,InputKeyOk,InputTypeShort); assert(a.count==4U && a.segments[1].duration==10U && a.segments[2].id==4U && timeline_total(a.segments,a.count)==60U);
 send(&a,InputKeyRight,InputTypeShort); assert(a.selected==2U && a.segments[2].id==2U);
 send(&a,InputKeyBack,InputTypeShort); assert(a.count==3U && a.segments[2].duration==40U && timeline_total(a.segments,a.count)==60U);
 send(&a,InputKeyOk,InputTypeLong); assert(a.count==4U && a.segments[2].id==2U && a.segments[2].duration==10U && a.selected==2U && timeline_total(a.segments,a.count)==60U);
 send(&a,InputKeyOk,InputTypeLong); assert(a.count==4U && a.segments[2].id==2U && a.segments[2].duration==10U && a.selected==2U);
 while(a.count<SEGMENT_CAPACITY) {
  uint8_t largest=0U;
  for(uint8_t i=1U;i<a.count;i++) if(a.segments[i].duration>a.segments[largest].duration) largest=i;
  if(a.segments[largest].duration<2U) break;
  a.selected=largest; split_selected(&a);
  assert(timeline_total(a.segments,a.count)==60U);
 }
 assert(a.count==SEGMENT_CAPACITY && timeline_total(a.segments,a.count)==60U);
 uint8_t one_tick=0U;
 for(uint8_t i=0U;i<a.count;i++) if(a.segments[i].duration==1U) one_tick=i;
 a.selected=one_tick; split_selected(&a); assert(a.count==SEGMENT_CAPACITY && timeline_total(a.segments,a.count)==60U);
 a.selected=0U; reorder_selected(&a,-1); assert(a.selected==0U && timeline_total(a.segments,a.count)==60U);
 while(a.count>1U) { a.selected=0U; merge_selected(&a); assert(timeline_total(a.segments,a.count)==60U); }
 merge_selected(&a); assert(a.count==1U && timeline_total(a.segments,a.count)==60U);
 return 0;
}
'''),
 ('b090_unit_panel','data/luna_dataset_1800/batches/batch_090/train_candidates.jsonl','b090_train_canvas_two_stage_unit_conversion',
  ['UNIT_COUNT'],['WizardPage','WizardStatus','UnitPanelApp'],['tenths_mm_per_unit'],['cycle_unit','convert_to_tenths','restore_committed_draft','commit_conversion','process_input'],r'''
static void send(UnitPanelApp* a, InputKey k) { InputEvent e={.key=k,.type=InputTypeShort}; bool running=true; process_input(a,&e,&running); assert(running); }
int main(void) {
 UnitPanelApp a={.page=WizardUnits,.from_unit=1U,.to_unit=2U,.value=25U};
 send(&a,InputKeyOk); assert(a.page==WizardValue); send(&a,InputKeyOk);
 assert(a.status==WizardCommitted && a.has_commit && a.result_tenths==98U && a.committed_value==25U);
 send(&a,InputKeyBack); send(&a,InputKeyRight); send(&a,InputKeyUp); send(&a,InputKeyUp); assert(a.from_unit==1U && a.to_unit==1U);
 send(&a,InputKeyOk); send(&a,InputKeyOk); assert(a.status==WizardSameUnit && a.result_tenths==98U && a.committed_value==25U);
 send(&a,InputKeyBack); send(&a,InputKeyDown); assert(a.to_unit==0U); send(&a,InputKeyOk);
 for(unsigned i=0;i<25;i++) send(&a,InputKeyDown);
 assert(a.value==0U);
 send(&a,InputKeyOk);
 assert(a.status==WizardZeroValue && a.result_tenths==98U && a.committed_to==2U);
 send(&a,InputKeyUp); send(&a,InputKeyOk); assert(a.status==WizardCommitted && a.committed_value==1U && a.result_tenths==100U);
 assert(convert_to_tenths(999U,2U,0U)==253746U);
 return 0;
}
'''),
 ('b092_tree','data/luna_dataset_1800/batches/batch_092/train_candidates.jsonl','b092_train_canvas_hierarchical_tree_browser',
  ['TREE_NODES','NO_NODE'],['TreeApp'],['parent_node','first_child','next_sibling'],['append_visible','visible_nodes','tree_move','tree_collapse','process_input'],r'''
int main(void) {
 TreeApp a={.expanded=1U,.selected=0U}; uint8_t v[TREE_NODES];
 assert(visible_nodes(a.expanded,v)==4U && v[0]==0U && v[1]==1U && v[2]==2U && v[3]==5U);
 InputEvent down={.key=InputKeyDown,.type=InputTypeShort}; process_input(&a,&down); assert(a.selected==1U);
 InputEvent right={.key=InputKeyRight,.type=InputTypeShort}; process_input(&a,&right);
 assert(visible_nodes(a.expanded,v)==6U && v[2]==3U && v[3]==4U);
 process_input(&a,&down); assert(a.selected==3U);
 InputEvent left={.key=InputKeyLeft,.type=InputTypeShort}; process_input(&a,&left);
 assert(a.selected==1U && (a.expanded&(1U<<1U))==0U);
 assert(visible_nodes(a.expanded,v)==4U && v[0]==0U && v[1]==1U && v[2]==2U && v[3]==5U);
 process_input(&a,&right); assert(visible_nodes(a.expanded,v)==6U && a.selected==1U);
 return 0;
}
'''),
 ('b092_filter','data/luna_dataset_1800/batches/batch_092/train_candidates.jsonl','b092_train_canvas_filtered_stable_multiselect',
  ['ITEM_COUNT'],['FilterApp'],['item_ids','item_group'],['item_visible','item_index','first_visible','visible_next','change_filter','toggle_visible','process_input'],r'''
static void send(FilterApp* a,InputKey k,InputType t){InputEvent e={.key=k,.type=t};process_input(a,&e);}
int main(void) {
 FilterApp a={.anchor_id=11U,.cursor_id=11U};
 send(&a,InputKeyOk,InputTypeShort); assert(a.selected_mask==1U && a.anchor_id==11U);
 send(&a,InputKeyRight,InputTypeShort); assert(a.filter==1U && a.cursor_id==11U);
 send(&a,InputKeyRight,InputTypeShort); assert(a.filter==2U && a.cursor_id==12U && a.anchor_id==11U && a.selected_mask==1U);
 send(&a,InputKeyOk,InputTypeLong); assert(a.selected_mask==0xABU && a.anchor_id==11U);
 send(&a,InputKeyRight,InputTypeShort); assert(a.filter==0U && a.cursor_id==11U && a.selected_mask==0xABU);
 send(&a,InputKeyOk,InputTypeLong); assert(a.selected_mask==0xFFU);
 send(&a,InputKeyOk,InputTypeLong); assert(a.selected_mask==0U && a.anchor_id==11U);
 send(&a,InputKeyLeft,InputTypeShort); assert(a.filter==2U && a.cursor_id==12U);
 send(&a,InputKeyBack,InputTypeShort); assert(a.selected_mask==0U);
 return 0;
}
'''),
 ('b092_pack','data/luna_dataset_1800/batches/batch_092/train_candidates.jsonl','b092_train_canvas_byte_budget_packing_planner',
  ['PACK_ITEMS','PACK_BUDGET_MAX'],['PackApp'],['weights','values'],['solve_pack','process_input'],r'''
int main(void) {
 PackApp a={.budget=10U,.eligible=0x3FU}; solve_pack(&a);
 assert(a.best_mask==26U && a.best_value==19U && a.best_count==3U);
 a.budget=7U; solve_pack(&a); assert(a.best_mask==12U && a.best_value==14U && a.best_count==2U);
 a.budget=10U; a.eligible&=(uint8_t)~(1U<<1U); solve_pack(&a);
 assert(a.best_mask==9U && a.best_value==19U && a.best_count==2U && (a.best_mask&a.eligible)==a.best_mask);
 a.budget=0U; solve_pack(&a); assert(a.best_mask==0U && a.best_value==0U && a.best_count==0U);
 a.budget=10U; InputEvent right={.key=InputKeyOk,.type=InputTypeShort}; a.focus=1U; process_input(&a,&right);
 assert((a.eligible&(1U<<1U))!=0U && a.best_mask==26U);
 return 0;
}
'''),
 ('b094_graph','data/luna_dataset_1800/batches/batch_094/train_candidates.jsonl','b094_train_canvas_finite_graph_cycle_guard',
  ['GRAPH_NODES'],['GraphApp'],[],['reachable','add_edge','process_input'],r'''
int main(void) {
 GraphApp a={.edges={0x02U,0x04U,0U,0U,0U,0U}}; uint8_t before[GRAPH_NODES];
 memcpy(before,a.edges,sizeof(before)); assert(reachable(&a,0U,2U));
 assert(!add_edge(&a,2U,0U) && memcmp(before,a.edges,sizeof(before))==0);
 assert(add_edge(&a,2U,3U) && add_edge(&a,3U,4U));
 memcpy(before,a.edges,sizeof(before)); assert(!add_edge(&a,4U,1U));
 assert(memcmp(before,a.edges,sizeof(before))==0);
 assert(!add_edge(&a,3U,3U)); assert(add_edge(&a,0U,1U));
 InputEvent ok={.key=InputKeyOk,.type=InputTypeShort}; a.from=4U;a.to=1U;process_input(&a,&ok);
 assert(a.rejected==1U && (a.edges[4]&0x02U)==0U);
 return 0;
}
'''),
 ('b094_text','data/luna_dataset_1800/batches/batch_094/train_candidates.jsonl','b094_train_canvas_text_range_clipboard',
  ['DOC_CAP','CLIP_CAP'],['TextApp'],[],['paste_clip','process_ascii','process_input'],r'''
static void input(TextApp* a,InputKey k){InputEvent e={.key=k,.type=InputTypeShort};process_input(a,&e);}
static void ascii(TextApp* a,uint8_t value){AsciiEvent e={.value=value};process_ascii(a,&e);}
int main(void) {
 TextApp a={.text="ABCDEFGHIJKLMNO",.length=15U,.anchor=2U,.cursor=6U};
 ascii(&a,0x0DU); assert(a.clip_length==4U && memcmp(a.clip,"CDEF",4U)==0);
 for(unsigned i=0U;i<6U;i++)input(&a,InputKeyLeft); input(&a,InputKeyOk);
 for(unsigned i=0U;i<4U;i++)input(&a,InputKeyRight); ascii(&a,0x09U);
 assert(strcmp(a.text,"CDEFEFGHIJKLMNO")==0 && a.length==15U && a.cursor==4U);
 for(unsigned i=0U;i<4U;i++)input(&a,InputKeyLeft); input(&a,InputKeyOk);
 for(unsigned i=0U;i<12U;i++)input(&a,InputKeyRight); ascii(&a,0x0DU); assert(a.clip_length==12U);
 for(unsigned i=0U;i<3U;i++)input(&a,InputKeyRight);
 for(unsigned i=0U;i<9U;i++)ascii(&a,(uint8_t)'X'); assert(a.length==24U && a.cursor==24U);
 for(unsigned i=0U;i<24U;i++)input(&a,InputKeyLeft); input(&a,InputKeyOk);
 for(unsigned i=0U;i<2U;i++)input(&a,InputKeyRight);
 char before[DOC_CAP+1U]; memcpy(before,a.text,sizeof(before)); uint8_t len=a.length,cursor=a.cursor,anchor=a.anchor;
 ascii(&a,0x09U); assert(a.rejected==1U && a.length==len && a.cursor==cursor && a.anchor==anchor && memcmp(a.text,before,sizeof(before))==0);
 return 0;
}
'''),
 ('b094_raster','data/luna_dataset_1800/batches/batch_094/train_candidates.jsonl','b094_train_canvas_reversible_raster_primitives',
  ['RASTER_SIDE'],['RasterApp'],[],['raster_save','raster_line','raster_rect','process_input'],r'''
int main(void) {
 RasterApp a={.x0=1U,.y0=1U,.x1=6U,.y1=5U};
 InputEvent ok={.key=InputKeyOk,.type=InputTypeShort}; process_input(&a,&ok);
 const uint8_t line[RASTER_SIDE]={0U,0x02U,0x04U,0x18U,0x20U,0x40U,0U,0U};
 assert(memcmp(a.rows,line,sizeof(line))==0);
 InputEvent back={.key=InputKeyBack,.type=InputTypeShort}; process_input(&a,&back);
 const uint8_t empty[RASTER_SIDE]={0}; assert(memcmp(a.rows,empty,sizeof(empty))==0 && !a.undo_valid);
 a.x0=6U;a.y0=5U;a.x1=1U;a.y1=1U;
 process_input(&a,&ok); assert(a.rows[1]==0x7EU && a.rows[5]==0x7EU); for(uint8_t y=2U;y<=4U;y++)assert(a.rows[y]==0x42U);
 assert(a.undo_valid && a.mode==0U); process_input(&a,&back); assert(memcmp(a.rows,empty,sizeof(empty))==0);
 a.x0=3U;a.y0=3U;a.x1=3U;a.y1=3U; process_input(&a,&ok); assert(a.rows[3]==0x08U);
 return 0;
}
'''),

]

def extract_candidate(path,cid):
    rows=[json.loads(x) for x in (ROOT/path).read_text().splitlines() if x.strip()]
    for row in rows:
        if row['seed']['candidate_id']==cid: return row
    raise KeyError(cid)
def assemble(src,defs,types,arrays,funcs,test):
    fragments=[]; metadata=[]
    for name in defs:
        frag,a,b=find_define(src,name); fragments.append(frag); metadata.append(('define '+name,a,b))
    for name in types:
        frag,a,b=find_typedef(src,name); fragments.append(frag); metadata.append(('typedef '+name,a,b))
    for name in arrays:
        frag,a,b=find_array(src,name); fragments.append(frag); metadata.append(('array '+name,a,b))
    for name in funcs:
        frag,a,b=find_func(src,name); fragments.append(frag); metadata.append(('function '+name,a,b))
    program=base+'\n'.join(fragments)+'\n'+test
    return program,metadata

runs=[]
for name,path,cid,defs,types,arrays,funcs,test in specs:
    row=extract_candidate(path,cid); src=row['seed']['exact_answer_files']['main.c']
    program,frags=assemble(src,defs,types,arrays,funcs,test)
    cpath=OUT/(name+'.c'); cpath.write_text(program)
    binary=OUT/name
    cmd=['clang','-std=gnu11','-Wall','-Wextra','-Werror','-O0',str(cpath),'-o',str(binary)]
    comp=subprocess.run(cmd,text=True,capture_output=True)
    run=None
    if comp.returncode==0: run=subprocess.run([str(binary)],text=True,capture_output=True,timeout=10)
    lines={}
    for label,a,b in frags: lines[label]={'line_range':line_range(src,a,b),'fragment_sha256':sha(src[a:b])}
    runs.append({'candidate_id':cid,'candidate_path':path,'candidate_main_sha256':sha(src),'model_harness_path':str(cpath.relative_to(ROOT)),'model_source_sha256':sha(program),'binary_sha256':sha(binary.read_bytes()) if binary.exists() else None,'compile_command':cmd,'compile_exit_code':comp.returncode,'compile_stdout':comp.stdout,'compile_stderr':comp.stderr,'run_exit_code':run.returncode if run else None,'run_stdout':run.stdout if run else None,'run_stderr':run.stderr if run else None,'extracted_candidate_fragment_line_ranges':lines,'fragment_ranges_refer_to':'exact_answer_files.main.c embedded in candidate seed'})

runner_sha=sha(Path(__file__).read_bytes())
report={'runner_path':str(Path(__file__).resolve()),'runner_sha256':runner_sha,'invocation':f'python3 {Path(__file__).resolve()} --output {OUT}','title':'Exact extracted Canvas/ViewPort pure-model checks','firmware_commit':COMMIT,'compiler':subprocess.run(['clang','--version'],text=True,capture_output=True).stdout.splitlines()[0],'limitations':'Compiles and executes exact extracted pure state/model declarations and helpers from candidate main.c. Uses exact InputKey enum from pinned F7 furi_hal_resources.h and exact InputType/InputEvent/AsciiEvent typedefs from pinned applications/services/input/input.h. FuriMessageQueue/FuriMutex are opaque forward declarations only. No GUI, mutex, queue, RTOS or device behavior is simulated; fresh SDK and independent lifecycle review remain required.','input_definitions':{'input_key':{'path':key_path,'sha256':sha(header),'line_range':line_range(key_src,key_start,key_end),'exact_source_fragment_sha256':sha(key_def)},'input_type':{'path':type_path,'sha256':sha(input_header),'line_range':line_range(input_src,type_start,type_end),'exact_source_fragment_sha256':sha(type_def)},'input_event':{'path':type_path,'sha256':sha(input_header),'line_range':line_range(input_src,event_start,event_end),'exact_source_fragment_sha256':sha(event_def)},'ascii_event':{'path':type_path,'sha256':sha(input_header),'line_range':line_range(input_src,ascii_start,ascii_end),'exact_source_fragment_sha256':sha(ascii_def)}},'runs':runs}
(OUT/'report.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'runner_sha256':runner_sha,'runs':[{k:r[k] for k in ('candidate_id','compile_exit_code','run_exit_code','model_source_sha256')} for r in runs],'report':str(OUT/'report.json')},indent=2))
if any(r['compile_exit_code']!=0 or r['run_exit_code']!=0 for r in runs): sys.exit(1)
