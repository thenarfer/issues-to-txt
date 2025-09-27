import responses

from github_issues_exporter.core import ExportConfig, _list_repos, _session, DEFAULT_API_BASE


def test_list_repos_user_and_owner_filter(mock_responses):
    sess = _session("t")
    url = f"{DEFAULT_API_BASE}/user/repos"
    payload = [
        {"name": "a", "full_name": "alice/a", "owner": {"login": "alice"}},
        {"name": "b", "full_name": "bob/b", "owner": {"login": "bob"}},
        {"name": "c", "full_name": "alice/c", "owner": {"login": "alice"}},
    ]
    with mock_responses as rsps:
        rsps.add(responses.GET, url, json=payload, status=200)
        repos = _list_repos(sess, ExportConfig(owner="alice"))
        names = [r["full_name"] for r in repos]
        assert names == ["alice/a", "alice/c"]


def test_list_repos_org(mock_responses):
    sess = _session("t")
    url = f"{DEFAULT_API_BASE}/orgs/myorg/repos"
    payload = [
        {"name": "x", "full_name": "myorg/x", "owner": {"login": "myorg"}},
        {"name": "y", "full_name": "myorg/y", "owner": {"login": "myorg"}},
    ]
    with mock_responses as rsps:
        rsps.add(responses.GET, url, json=payload, status=200)
        repos = _list_repos(sess, ExportConfig(org="myorg"))
        assert [r["full_name"] for r in repos] == ["myorg/x", "myorg/y"]
