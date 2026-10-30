import json
from pathlib import Path
source=Path('data/luna_dataset_1800/batches/batch_001/run/release/train.jsonl')
out=Path(__file__).parents[1]/'train_candidates.jsonl'
# One deliberately broken SDK call/signature/constant per accepted parent program.
repair={
'b001_train_crc_01':('0xCBF43926U','CRC32_CHECK_VALUE','undefined CRC check constant'),
'b001_train_crc_02':('crc32_calc_buffer(before, NULL, 0U)','crc32_calc_buffer_update(before, NULL, 0U)','non-exported buffer update function name'),
'b001_train_crc_03':('crc32_calc_buffer(0U, all, sizeof(all) - 1U)','crc32_calc_buffer(0U, all, sizeof(all) - 1U, 0U)','extra argument to three-parameter buffer calculator'),
'b001_train_crc_04':('crc32_calc_buffer(0U, bytes, sizeof(bytes))','crc32_calc_bytes(0U, bytes, sizeof(bytes))','non-exported CRC bytes function name'),
'b001_train_crc_05':('crc32_calc_buffer(1U, bytes, 3U)','crc32_calc_buffer(1U, bytes, 3U, NULL)','extra callback argument to buffer calculator'),
'b001_train_hex_01':("hex_char_to_uint8('a', 'F', &value)","hex_ascii_to_uint8('a', 'F', &value)",'non-exported hex conversion function name'),
'b001_train_hex_02':("hex_char_to_uint8('G', '1', &value)","hex_char_to_uint8('G', '1')",'missing output pointer argument'),
'b001_train_hex_03':('hex_chars_to_uint8("01aF", bytes)','hex_chars_to_uint8("01aF", bytes, sizeof(bytes))','extra length argument to two-parameter byte parser'),
'b001_train_hex_04':('hex_chars_to_uint64("0123456789aBcDeF", &value)','hex_chars_to_uint64_be("0123456789aBcDeF", &value)','non-exported endian-specific conversion function'),
'b001_train_hex_05':('uint8_to_hex_chars(bytes, text, 4)','uint8_to_hex_chars(bytes, text)','missing output length argument'),
'b001_train_hex_06':('uint8_to_hex_chars(&byte, &output, 0)','uint8_to_hex_string(&byte, &output, 0)','non-exported hex formatting function name'),
'b001_train_mtx_01':('FuriMutexTypeRecursive','FuriMutexTypeRecursiveLock','undefined mutex type enumerator'),
'b001_train_mtx_02':('furi_mutex_acquire(m, 0U)','furi_mutex_acquire(m, 0U, NULL)','extra argument to two-parameter acquire function'),
'b001_train_mtx_03':('furi_mutex_get_owner(m)','furi_mutex_owner(m)','non-exported mutex owner function name'),
'b001_train_str_01':('furi_string_alloc_printf("T=%+d;N=%u", -7, 12U)','furi_string_printf_alloc("T=%+d;N=%u", -7, 12U)','non-exported formatted allocation function name'),
'b001_train_str_03':('furi_string_end_withi_str(s, ".bin")','furi_string_end_withi_str(s, ".bin", 0U)','extra argument to two-parameter suffix predicate'),
'b001_train_str_04':('FURI_STRING_FAILURE','FURI_STRING_NOT_FOUND','undefined string search sentinel'),
'b001_train_str_05':('furi_string_replace_all_str(s, "red", "x")','furi_string_replace_all_str(s, "red")','missing replacement argument'),
'b001_train_str_06':('furi_string_swap(left, right)','furi_string_exchange(left, right)','non-exported string exchange function name'),
'b001_train_var_01':('varint_uint32_pack(127U, out)','varint_uint32_encode(127U, out)','non-exported unsigned varint encoding function name'),
'b001_train_var_02':('varint_uint32_pack(UINT32_MAX, out)','varint_uint32_pack(UINT32_MAX, out, sizeof(out))','extra length argument to two-parameter pack function'),
'b001_train_var_03':('varint_int32_pack(values[i], out)','varint_int32_pack(values[i], out, sizeof(out))','extra length argument to signed pack function'),
'b001_train_var_04':('varint_uint32_unpack(&value, out, 1U)','varint_uint32_decode(&value, out, 1U)','non-exported unsigned varint decoder function name'),
'b001_train_var_05':('varint_int32_pack(low, out)','varint_int32_encode(low, out)','non-exported signed varint encoding function name'),
'b001_train_var_06':('varint_uint32_unpack(&value, input, sizeof(input))','varint_uint32_unpack(&value, input)','missing input-size argument to three-parameter unpack function'),
}
rows=[]
for parent in map(json.loads,source.open()):
 pid=parent['candidate_id']
 if pid not in repair: continue
 fname=next(n for n in parent['exact_answer_files'] if n.endswith('.c'))
 correct=parent['exact_answer_files'][fname]
 old,new,issue=repair[pid]
 if correct.count(old)<1: raise ValueError((pid,old,correct.count(old)))
 broken=correct.replace(old,new,1)
 # Keep full source unchanged apart from the one selected SDK misuse.
 diff=[line for line in zip(correct.splitlines(),broken.splitlines()) if line[0]!=line[1]]
 if len(diff)!=1: raise ValueError((pid,diff))
 cid='b003_train_repair_'+pid
 scenario=f"repair {parent['task_family']} {issue}"
 prompt=(f"Repair the compiler failure in `{fname}` for the pinned Flipper SDK. Return the complete corrected C source and `application.fam`. Preserve the program's existing checks and behavior, use the exported API signature, and retain its cleanup.")
 rationale=(f"The broken source passes {issue} at the marked call/site. Replace it with the exact exported API/constant already used by the verified answer. This restores the original intended checks while preserving every existing allocation, release, and return path. The broken-to-correct change is limited to that one compiler issue.")
 seed={
  'candidate_id':cid,'bucket':'A','task_category':'compiler_error_repair','task_family':parent['task_family'],
  'origin_type':parent['origin_type'],'source_repo':parent['source_repo'],'repo_key':parent['repo_key'],
  'source_paths':parent['source_paths'],'git_commit':parent['git_commit'],'git_blob_shas':parent['git_blob_shas'],
  'sha256_hashes':parent['sha256_hashes'],'license':parent['license'],'pin_version':parent['pin_version'],
  'developer_prompt':prompt,'architectural_explanation':rationale,
  'exact_answer_files':parent['exact_answer_files'],'initial_broken_files':{'application.fam':parent['exact_answer_files']['application.fam'],fname:broken},
 }
 rows.append({'seed':seed,'split':'train','generator':{'model':'gpt-6-luna','effort':'medium','method':'native_agent_authored','session_id':'01a1894c-a0f5-72f0-a65a-ce26afdba55a'},'scenario':scenario,'parent_candidate_id':pid,'transformation_description':issue})
if len(rows)!=25: raise ValueError(f'expected 25 parents, found {len(rows)}')
for row in rows:
 broken=row['seed']['initial_broken_files']
 if set(broken)!={'application.fam',next(n for n in row['seed']['exact_answer_files'] if n.endswith('.c'))}:
  raise ValueError(f"repair input must include its manifest and C source: {row['seed']['candidate_id']}")
with out.open('w') as f:
 for row in rows: f.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n')
print('wrote',len(rows))
