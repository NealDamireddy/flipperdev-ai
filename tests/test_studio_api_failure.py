"""Real installed compiler rejects an invented API in the complete Studio worker."""
import json
from pathlib import Path

import pytest

from flipperdev.harness.model_contract import ModelTurnResponse, NormalizedToolCall, TerminationReason
from flipperdev.studio import worker
from flipperdev.studio.state import read, save


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.ufbt
@pytest.mark.skipif(not (ROOT / '.ufbt/current/sdk_headers/f7_sdk/furi/furi.h').exists(), reason='Installed SDK required')
def test_unavailable_api_cannot_become_studio_success(tmp_path, monkeypatch):
    from flipperdev.verification.build_profiles import configured_target
    save(tmp_path / 'config.json', {'id': 'b' * 32, 'title': 'Unsupported API replay',
        'prompt': 'Create a minimal application', 'profile': 'custom', 'frontier': False,
        'build_target': configured_target('momentum')})
    turns = []

    def replay(self, request):
        if not request.tools:
            return ModelTurnResponse(provider_name='replay', model_id='replay',
                termination_reason=TerminationReason.COMPLETE, assistant_text='Use the required SDK API.')
        turns.append(request)
        if len(turns) > 1:
            return ModelTurnResponse(provider_name='replay', model_id='replay',
                termination_reason=TerminationReason.COMPLETE, assistant_text='The API is unavailable; cannot repair.')
        state = json.loads(request.messages[-1].content.split('\n', 1)[1])
        old = next(item for item in state['current_files'] if item['rel_path'] == 'main.c')
        return ModelTurnResponse(provider_name='replay', model_id='replay',
            termination_reason=TerminationReason.TOOL_CALL,
            tool_calls=[NormalizedToolCall(call_id='unsupported', tool_name='write_source', arguments={
                'rel_path': 'main.c', 'expected_sha256': old['sha256'],
                'content': old['content'] + '\nint unsupported(void) { return flipper_api_that_does_not_exist(); }\n'})])

    monkeypatch.setattr(worker.JournalAdapter, 'generate_turn', replay)
    monkeypatch.setattr(worker, 'check_ready', lambda config: {'ready': True, 'scope': 'offline replay'})
    worker.run(tmp_path)
    assert read(tmp_path / 'status.json')['verified_success'] is False
    result = read(tmp_path / 'result.json')
    assert not result['verified_success']
    assert not result['final_verification']['build_succeeded']
    assert result['final_verification']['compiler_error_count'] > 0
    assert not (tmp_path / 'artifacts.json').exists()
    assert any('flipper_api_that_does_not_exist' in p.read_text(errors='replace')
               for p in (tmp_path / 'evidence').rglob('*.txt'))
