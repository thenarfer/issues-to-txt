import responses

from github_issues_exporter.core import ExportConfig, _list_repo_issues, _issues_params, _session, DEFAULT_API_BASE


def test_issues_params_since_date():
    cfg = ExportConfig(since="2025-01-02")
    p = _issues_params(cfg)
    assert "since" in p
    # Should be ISO-like with timezone when given a date
    assert p["since"].endswith("+00:00") or p["since"].endswith("Z")


def test_list_repo_issues_excludes_prs_by_default(mock_responses):
    sess = _session("t")
    url = f"{DEFAULT_API_BASE}/repos/alice/a/issues"
    issues = [
        {"number": 1, "title": "real issue"},
        {"number": 2, "title": "this is a PR", "pull_request": {"url": "..."}}  # PRs have this key
    ]
    with mock_responses as rsps:
        rsps.add(responses.GET, url, json=issues, status=200)
        out = _list_repo_issues(sess, ExportConfig(), "alice", "a")
        assert [i["number"] for i in out] == [1]


def test_list_repo_issues_includes_prs_when_flag(mock_responses):
    sess = _session("t")
    url = f"{DEFAULT_API_BASE}/repos/alice/a/issues"
    issues = [
        {"number": 1, "title": "real issue"},
        {"number": 2, "title": "this is a PR", "pull_request": {"url": "..."}} 
    ]
    with mock_responses as rsps:
        rsps.add(responses.GET, url, json=issues, status=200)
        out = _list_repo_issues(sess, ExportConfig(include_prs=True), "alice", "a")
        assert [i["number"] for i in out] == [1, 2]
