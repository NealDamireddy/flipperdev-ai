"""Evidence-only comparison metrics; no model judge or inferred success."""
import argparse,collections,json
from pathlib import Path


def summarize(root):
    rows=[]
    for folder in sorted((root/'runs').glob('*')):
        result=json.loads((folder/'result.json').read_text()) if (folder/'result.json').exists() else {}
        steps=[json.loads(l) for l in (folder/'evidence/trace.jsonl').read_text().splitlines()] if (folder/'evidence/trace.jsonl').exists() else []
        calls=[];queries=[];errors=[];first_edit=None;first_template=None;first_c_edit=None;first_build=None;first_pass=None
        for step in steps:
            for obs in step['environment_observations']:
                name=obs['tool_name'];calls.append(name)
                if obs['side_effects_occurred'] and name=='scaffold_application' and first_template is None:first_template=step['step_index']
                if obs['side_effects_occurred'] and name in ('write_file','patch_file','write_source') and first_edit is None:first_edit=step['step_index']
                if first_c_edit is None and name in ('write_file','patch_file','write_source') and any(m['rel_path'].endswith(('.c','.h')) for m in obs['file_mutations']):first_c_edit=step['step_index']
                if first_build is None and name=='compile_with_ufbt' and obs['output_summary'].get('build',{}).get('success'):first_build=step['step_index']
                if not obs['success']:errors.append({'step':step['step_index'],'tool':name,'output':obs['output_summary']})
            if first_build is None and step['verified_outcome']['build_succeeded']:first_build=step['step_index']
            if first_pass is None and step['verified_outcome']['verified_pass']:first_pass=step['step_index']
            for action in step['harness_actions']:
                if action['tool_name'] in ('search_api_symbols','search_firmware_docs','read_sdk_header'):
                    queries.append(json.dumps([action['tool_name'],action.get('validated_arguments')],sort_keys=True))
        sent_chars=[];prompts=[]
        for p in sorted((folder/'model_turns').glob('*.request.json')):
            sent_chars.append(len(p.read_text()))
            response=p.with_name(p.name.replace('.request.json','.response.json'))
            if response.exists():prompts.append(json.loads(response.read_text())['usage']['prompt_tokens'])
        counts=collections.Counter(calls)
        rows.append({'run':folder.name,'status':result.get('stop_reason','IN_PROGRESS' if not (folder/'error.json').exists() else 'RUNNER_ERROR'),'passed':result.get('verified_success',False),'turns':len(steps),'first_model_edit_turn':first_edit,'first_c_edit_turn':first_c_edit,'first_successful_build_turn':first_build,'first_verified_turn':first_pass,'first_scaffold_turn':first_template,'retrieval_calls':len(queries),'repeated_identical_retrievals':len(queries)-len(set(queries)),'tool_counts':dict(counts),'tool_errors':errors,'prompt_tokens':result.get('total_prompt_tokens',sum(prompts)),'output_tokens':result.get('total_completion_tokens'),'largest_prompt_tokens':max(prompts,default=0),'normalized_request_chars':sum(sent_chars),'frontier_calls':result.get('frontier_calls',0),'controller_builds':result.get('controller_builds',0),'final_verification':result.get('final_verification',{}),'elapsed_ms':result.get('total_elapsed_ms')})
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);a=p.parse_args();rows=summarize(a.root)
    (a.root/'metrics.json').write_text(json.dumps(rows,indent=2)+'\n')
    for r in rows:print(r['run'],r['status'],'turns',r['turns'],'lookup',r['retrieval_calls'],'first_edit',r['first_model_edit_turn'],'tokens',r['prompt_tokens'])
