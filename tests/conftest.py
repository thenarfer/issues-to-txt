import os
import shutil
import tempfile
from contextlib import contextmanager

import pytest
import responses
from freezegun import freeze_time


@pytest.fixture(autouse=True)
def freeze_now():
    # Stabilize timestamps so filenames/headers are predictable
    with freeze_time("2025-09-27 12:00:00"):
        yield


@pytest.fixture()
def temp_cwd(monkeypatch):
    d = tempfile.mkdtemp(prefix="gh-exporter-tests-")
    old = os.getcwd()
    monkeypatch.chdir(d)
    try:
        yield d
    finally:
        os.chdir(old)
        shutil.rmtree(d, ignore_errors=True)


@pytest.fixture()
def no_env_token(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)


@pytest.fixture()
def secrets_file(tmp_path):
    p = tmp_path / ".secrets"
    return str(p)


@pytest.fixture()
def mock_responses():
    """
    Fixture wrapper around responses.RequestsMock so tests can use:
      with mock_responses as rsps: ...
    """
    with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:
        yield rsps
