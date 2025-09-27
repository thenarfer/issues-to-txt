import os
import subprocess
import sys
import types

import pytest

from github_issues_exporter.core import ExportConfig, _get_token, _read_token_from_secrets


def test_read_token_from_secrets(tmp_path):
    p = tmp_path / ".secrets"
    p.write_text('GITHUB_TOKEN=abc123\n', encoding="utf-8")
    assert _read_token_from_secrets(str(p)) == "abc123"


def test_get_token_priority_explicit(monkeypatch, tmp_path):
    cfg = ExportConfig(token="EXPLICIT", secrets_file=str(tmp_path / ".secrets"))
    assert _get_token(cfg) == "EXPLICIT"


def test_get_token_priority_env(monkeypatch, tmp_path):
    monkeypatch.setenv("GITHUB_TOKEN", "FROM_ENV")
    cfg = ExportConfig(token=None, secrets_file=str(tmp_path / ".secrets"))
    assert _get_token(cfg) == "FROM_ENV"


def test_get_token_priority_gh_cli(monkeypatch, tmp_path):
    # Simulate no env
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)

    # Fake subprocess output for `gh auth token`
    def fake_check_output(args, text=False):
        assert "gh" in args[0]
        return "FROM_GH\n"

    monkeypatch.setattr(subprocess, "check_output", fake_check_output)
    cfg = ExportConfig(secrets_file=str(tmp_path / ".secrets"))
    assert _get_token(cfg) == "FROM_GH"


def test_get_token_from_secrets(monkeypatch, tmp_path):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    # Make gh fail
    def fake_check_output(args, text=False):
        raise FileNotFoundError
    monkeypatch.setattr(subprocess, "check_output", fake_check_output)

    p = tmp_path / ".secrets"
    p.write_text('GITHUB_TOKEN=FROM_FILE\n', encoding="utf-8")
    cfg = ExportConfig(secrets_file=str(p))
    assert _get_token(cfg) == "FROM_FILE"


def test_get_token_none_raises(monkeypatch, tmp_path):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    def fake_check_output(args, text=False):
        raise FileNotFoundError
    monkeypatch.setattr(subprocess, "check_output", fake_check_output)

    cfg = ExportConfig(secrets_file=str(tmp_path / ".secrets"))
    with pytest.raises(RuntimeError):
        _get_token(cfg)
