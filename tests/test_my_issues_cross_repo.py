import responses

from github_issues_exporter.core import ExportConfig, _list_my_issues, _session, DEFAULT_API_BASE


def test_my_issues_filters_and_repo_name(mock_responses):
    sess = _session("t")
    url = f"{DEFAULT_API_BASE}/issues"
    items = [
        {"number": 11, "title": "foo", "repository": {"full_name": "alice/a"}},
        {"number": 12, "title": "bar", "repository": {"full_name": "bob/b"}, "pull_request": {"url": "pr"}}
    ]
    with mock_responses as rsps:
        rsps.add(responses.GET, url, json=items, status=200)
        out = _list_my_issues(sess, ExportConfig(my_issues=True))  # default include_prs=False
        # PR excluded; only issue 11 remains
        assert [i["number"] for i in out] == [11]
        assert out[0]["repository"]["full_name"] == "alice/a"
