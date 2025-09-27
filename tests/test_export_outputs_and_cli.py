import io
import os
import sys

import responses

from github_issues_exporter.core import ExportConfig, export_issues, _session, DEFAULT_API_BASE
from github_issues_exporter import cli


def add_user_mock(rsps, login="me"):
    rsps.add(
        responses.GET,
        f"{DEFAULT_API_BASE}/user",
        json={"login": login},
        headers={"X-OAuth-Scopes": "repo,read:org"},
        status=200,
    )


def test_export_full_flow_user_repos_txt_and_jsonl(temp_cwd, mock_responses):
    cfg = ExportConfig(outfile="out.txt", include_prs=False)

    with mock_responses as rsps:
        add_user_mock(rsps)
        rsps.add(
            responses.GET, f"{DEFAULT_API_BASE}/user/repos",
            json=[
                {"name": "a", "full_name": "alice/a", "owner": {"login": "alice"}},
                {"name": "b", "full_name": "bob/b", "owner": {"login": "bob"}},
            ],
            status=200,
        )
        rsps.add(
            responses.GET, f"{DEFAULT_API_BASE}/repos/alice/a/issues",
            json=[{"number": 1, "title": "alpha"}],
            status=200,
        )
        rsps.add(
            responses.GET, f"{DEFAULT_API_BASE}/repos/bob/b/issues",
            json=[{"number": 2, "title": "beta", "pull_request": {"url": "pr"}}],
            status=200,
        )

        txt, jsonl = export_issues(cfg)
        # Files created
        assert os.path.exists(txt)
        assert os.path.exists(jsonl)

        # TXT contains summary counts and specific repo headings
        content = open(txt, encoding="utf-8").read()
        assert "Repository: alice/a" in content
        assert "Issues exported: 1" in content  # PR excluded


def test_cli_my_issues_path(temp_cwd, monkeypatch, mock_responses):
    argv = ["prog", "--my-issues", "--outfile", "mine.txt", "--no-jsonl"]
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.setattr(sys, "argv", argv)

    with mock_responses as rsps:
        add_user_mock(rsps)
        rsps.add(
            responses.GET, f"{DEFAULT_API_BASE}/issues",
            json=[
                {"number": 10, "title": "mine", "repository": {"full_name": "alice/a"}}
            ],
            status=200,
        )
        cli.main()
        assert os.path.exists("mine.txt")
        content = open("mine.txt", encoding="utf-8").read()
        assert "#10 [".split()[0] in content  # presence of issue block
