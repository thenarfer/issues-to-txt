import time

import responses
from responses import matchers

from github_issues_exporter.core import _paginate, _session

API = "https://api.github.com"


def make_link(next_url=None):
    if not next_url:
        return ""
    return f'<{next_url}>; rel="next"'


def test_paginate_success_and_link_headers(mock_responses):
    token = "t"
    sess = _session(token)
    url_base = f"{API}/foo"
    # First call starts at ?page=1; second goes to ?page=2 via Link header
    url1 = f"{url_base}?page=1"
    url2 = f"{url_base}?page=2"

    with mock_responses as rsps:
        # First page: _paginate adds per_page=100
        rsps.add(
            method=responses.GET,
            url=url_base,
            json=[{"id": 1}, {"id": 2}],
            headers={"Link": make_link(url2)},
            match=[matchers.query_param_matcher({"page": "1", "per_page": "100"})],
            status=200,
        )
        # Second page: follow Link URL; params cleared => no per_page
        rsps.add(
            method=responses.GET,
            url=url_base,
            json=[{"id": 3}],
            headers={},
            match=[matchers.query_param_matcher({"page": "2"})],
            status=200,
        )

        items = list(_paginate(sess, url1, {}, timeout=1.0, verbose=True))
        assert [x["id"] for x in items] == [1, 2, 3]


def test_rate_limit_then_success(mock_responses, monkeypatch):
    token = "t"
    sess = _session(token)
    url = f"{API}/rate"

    monkeypatch.setattr(time, "sleep", lambda s: None)

    with mock_responses as rsps:
        rsps.add(
            responses.GET,
            url,
            json={"message": "API rate limit exceeded"},
            headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "9999999999"},
            match=[matchers.query_param_matcher({"per_page": "100"})],
            status=403,
        )
        rsps.add(
            responses.GET,
            url,
            json=[{"ok": 1}],
            match=[matchers.query_param_matcher({"per_page": "100"})],
            status=200,
        )

        items = list(_paginate(sess, url, {}, timeout=1.0, verbose=True))
        assert items == [{"ok": 1}]


def test_abuse_detection_then_success(mock_responses, monkeypatch):
    token = "t"
    sess = _session(token)
    url = f"{API}/abuse"

    monkeypatch.setattr(time, "sleep", lambda s: None)

    with mock_responses as rsps:
        rsps.add(
            responses.GET,
            url,
            json={"message": "You have triggered an abuse detection mechanism"},
            match=[matchers.query_param_matcher({"per_page": "100"})],
            status=403,
        )
        rsps.add(
            responses.GET,
            url,
            json=[{"ok": 1}],
            match=[matchers.query_param_matcher({"per_page": "100"})],
            status=200,
        )

        items = list(_paginate(sess, url, {}, timeout=1.0, verbose=True))
        assert items == [{"ok": 1}]


def test_5xx_then_success(mock_responses, monkeypatch):
    token = "t"
    sess = _session(token)
    url = f"{API}/flaky"

    monkeypatch.setattr(time, "sleep", lambda s: None)

    with mock_responses as rsps:
        rsps.add(
            responses.GET,
            url,
            json={"message": "bad gateway"},
            match=[matchers.query_param_matcher({"per_page": "100"})],
            status=502,
        )
        rsps.add(
            responses.GET,
            url,
            json=[{"ok": 1}],
            match=[matchers.query_param_matcher({"per_page": "100"})],
            status=200,
        )

        items = list(_paginate(sess, url, {}, timeout=1.0, verbose=True))
        assert items == [{"ok": 1}]
