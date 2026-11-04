import json

from flipper_hardware import cli


def test_discovery_outputs_json(monkeypatch, capsys):
    monkeypatch.setattr(cli, "discover_devices", lambda: [{"port": "fake"}])
    assert cli.main(["discover"]) == 0
    assert json.loads(capsys.readouterr().out) == {"status": "OK", "devices": [{"port": "fake"}]}


def test_cli_malformed_case_returns_error(tmp_path, capsys):
    case = tmp_path / "broken.json"
    case.write_text('{"version": 1, "version": 1}')
    assert cli.main(["run-case", str(case), "--evidence-dir", str(tmp_path / "evidence")]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "ERROR"
    assert "duplicate" in report["error"]["message"]


def test_cli_unknown_command_is_json_error(capsys):
    assert cli.main(["raw-terminal"]) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "ERROR"
