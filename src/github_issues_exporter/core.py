from __future__ import annotations

import json
import os
import shlex
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional, Tuple

import requests


DEFAULT_API_BASE = "https://api.github.com"


@dataclass
class ExportConfig:
    api_base: str = DEFAULT_API_BASE
    state: str = "all"                # "open" | "closed" | "all"
    include_prs: bool = False
    owner: Optional[str] = None       # filter to repos where owner login == this
    org: Optional[str] = None         # filter to repos under this org
    repo: Optional[str] = None        # filter to a specific repo name (with owner/org)
    outfile: Optional[str] = None
    timeout: float = 30.0
    max_repos: Optional[int] = None
    secrets_file: str = ".secrets"
    token: Optional[str] = None

    # Filters
    since: Optional[str] = None       # ISO date (YYYY-MM-DD) or ISO datetime
    assignee: Optional[str] = None
    creator: Optional[str] = None
    labels: Optional[str] = None      # comma-separated as GitHub expects
    milestone: Optional[str] = None

    # Cross-repo endpoint for the authenticated user
    my_issues: bool = False           # use GET /issues
    my_filter: str = "assigned"       # assigned|created|mentioned|subscribed|all

    # Output & behavior
    write_jsonl: bool = True
    continue_on_error: bool = False
    verbose: bool = False


# ---------- Token discovery ----------

def _read_token_from_secrets(path: str) -> Optional[str]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                if "=" in s:
                    k, v = s.split("=", 1)
                    if k.strip() == "GITHUB_TOKEN":
                        return v.strip().strip('"\'')

    except FileNotFoundError:
        return None
    return None


def _get_token(cfg: ExportConfig) -> str:
    # Priority: explicit -> env -> gh -> .secrets
    if cfg.token:
        return cfg.token

    env = os.getenv("GITHUB_TOKEN")
    if env:
        return env

    # Try GitHub CLI
    try:
        out = subprocess.check_output(shlex.split("gh auth token"), text=True).strip()
        if out:
            return out
    except Exception:
        pass

    secret = _read_token_from_secrets(cfg.secrets_file)
    if secret:
        return secret

    raise RuntimeError(
        "No GitHub token found. Use --token, set GITHUB_TOKEN, add it to .secrets, "
        "or authenticate with GitHub CLI (gh auth login)."
    )


# ---------- HTTP session & pagination ----------

def _session(token: str) -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "User-Agent": "github-issues-exporter/0.1.0",
    })
    return s


def _retry_sleep(attempt: int, reset_epoch: Optional[int], minimum: float = 1.0) -> float:
    base = max(minimum, 2 ** attempt + attempt * 0.111)  # exponential + tiny linear
    if reset_epoch:
        wait_reset = max(0, reset_epoch - int(time.time()) + 1)
        return max(base, wait_reset)
    return base


def _paginate(
    session: requests.Session,
    url: str,
    params: Optional[Dict] = None,
    timeout: float = 30.0,
    verbose: bool = False,
) -> Iterable[Dict]:
    """
    Robust pagination with backoff; yields items across all pages.
    Handles 429, 5xx, 403 rate-limit and 'abuse detection' responses.
    """
    params = dict(params or {})
    params.setdefault("per_page", 100)

    while url:
        for attempt in range(6):
            r = session.get(url, params=params, timeout=timeout)
            # Rate limit exhausted
            if r.status_code == 403 and r.headers.get("X-RateLimit-Remaining") == "0":
                reset = int(r.headers.get("X-RateLimit-Reset", "0") or "0")
                wait = _retry_sleep(attempt, reset)
                if verbose:
                    print(f"[rate-limit] sleeping {wait:.1f}s (reset={reset})")
                time.sleep(wait)
                continue

            # Abuse detection or secondary rate limit
            if r.status_code == 403 and ("abuse" in (r.text or "").lower() or "secondary rate" in (r.text or "").lower()):
                wait = _retry_sleep(attempt, None)
                if verbose:
                    print(f"[abuse-detection] sleeping {wait:.1f}s")
                time.sleep(wait)
                continue

            # Retryable statuses
            if r.status_code in (429, 502, 503, 504):
                reset = int(r.headers.get("X-RateLimit-Reset", "0") or "0")
                wait = _retry_sleep(attempt, reset)
                if verbose:
                    print(f"[http {r.status_code}] sleeping {wait:.1f}s")
                time.sleep(wait)
                continue

            # Success or non-retryable error
            r.raise_for_status()
            data = r.json()
            if isinstance(data, list):
                for item in data:
                    yield item
            else:
                for item in data.get("items", []):
                    yield item

            # Find next page
            next_url = None
            link = r.headers.get("Link", "")
            if link:
                for part in (p.strip() for p in link.split(",")):
                    if 'rel="next"' in part:
                        next_url = part[part.find("<") + 1 : part.find(">")]
                        break
            url = next_url
            params = {}  # don't resend params after first page
            break  # proceed to next page
        else:
            # exhausted retries
            r.raise_for_status()


# ---------- Data fetchers ----------

def _list_repos(session: requests.Session, cfg: ExportConfig) -> List[Dict]:
    # If both owner/org and repo are provided, try to hit the exact repo endpoint first
    if cfg.repo and (cfg.owner or cfg.org):
        namespace = cfg.org or cfg.owner  # exactly one should be set
        url = f"{cfg.api_base}/repos/{namespace}/{cfg.repo}"
        try:
            r = session.get(url, timeout=cfg.timeout)
            r.raise_for_status()
            repo = r.json()
            return [repo]
        except requests.HTTPError:
            # fall back to broader listing below
            pass

    if cfg.org:
        url = f"{cfg.api_base}/orgs/{cfg.org}/repos"
        repos = list(_paginate(session, url, {"type": "all"}, timeout=cfg.timeout, verbose=cfg.verbose))
    else:
        url = f"{cfg.api_base}/user/repos"
        repos = list(_paginate(
            session,
            url,
            {"affiliation": "owner,collaborator,organization_member"},
            timeout=cfg.timeout,
            verbose=cfg.verbose,
        ))
        if cfg.owner:
            repos = [r for r in repos if (r.get("owner") or {}).get("login", "").lower() == cfg.owner.lower()]

    # Filter by repo name if requested
    if cfg.repo:
        repos = [r for r in repos if (r.get("name", "").lower() == cfg.repo.lower())]

    repos.sort(key=lambda r: ((r.get("owner") or {}).get("login", "").lower(), r.get("name", "").lower()))
    if cfg.max_repos:
        repos = repos[: cfg.max_repos]
    return repos


def _issues_params(cfg: ExportConfig) -> Dict[str, str]:
    p: Dict[str, str] = {"state": cfg.state}
    if cfg.since:
        # Accept either date or datetime; GitHub expects ISO 8601 datetime
        try:
            # If just date, convert to midnight UTC
            if len(cfg.since) == 10:
                dt = datetime.strptime(cfg.since, "%Y-%m-%d")
                p["since"] = dt.replace(tzinfo=timezone.utc).isoformat()
            else:
                # Assume already ISO-ish
                p["since"] = cfg.since
        except Exception:
            p["since"] = cfg.since
    if cfg.assignee:
        p["assignee"] = cfg.assignee
    if cfg.creator:
        p["creator"] = cfg.creator
    if cfg.labels:
        p["labels"] = cfg.labels   # comma-separated
    if cfg.milestone:
        p["milestone"] = cfg.milestone
    return p


def _list_repo_issues(session: requests.Session, cfg: ExportConfig, owner: str, repo: str) -> List[Dict]:
    url = f"{cfg.api_base}/repos/{owner}/{repo}/issues"
    params = _issues_params(cfg)
    issues = list(_paginate(session, url, params, timeout=cfg.timeout, verbose=cfg.verbose))
    if not cfg.include_prs:
        issues = [i for i in issues if "pull_request" not in i]
    issues.sort(key=lambda i: i.get("number", 0))
    return issues


def _list_my_issues(session: requests.Session, cfg: ExportConfig) -> List[Dict]:
    """
    Cross-repo issues for the authenticated user:
    https://docs.github.com/en/rest/issues/issues#list-issues-assigned-to-the-authenticated-user
    """
    url = f"{cfg.api_base}/issues"
    params = _issues_params(cfg)
    # 'filter' controls scope; 'assigned' is a sensible default
    params["filter"] = cfg.my_filter
    items = list(_paginate(session, url, params, timeout=cfg.timeout, verbose=cfg.verbose))
    if not cfg.include_prs:
        items = [i for i in items if "pull_request" not in i]
    # best-effort stable sort
    items.sort(key=lambda i: ((i.get("repository") or {}).get("full_name", ""), i.get("number", 0)))
    return items


# ---------- Formatting ----------

def _wrap(text: str, width: int = 100, indent: int = 2, max_lines: int = 25) -> str:
    import textwrap
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines: List[str] = []
    for para in text.split("\n"):
        lines.extend(textwrap.wrap(para, width=width, subsequent_indent=" " * indent) or [""])
    if len(lines) > max_lines:
        lines = lines[: max_lines - 1] + [" " * indent + "… (truncated)"]
    return "\n".join(lines)


def _fmt_issue_block(repo_full_name: str, issue: Dict) -> str:
    number = issue.get("number")
    state = (issue.get("state") or "").upper()
    title = (issue.get("title") or "").strip()
    user = (issue.get("user") or {}).get("login", "")
    labels = ", ".join([lbl.get("name", "") for lbl in issue.get("labels", [])]) or "-"
    assignees = ", ".join([(a or {}).get("login", "") for a in issue.get("assignees", [])]) or "-"
    created = issue.get("created_at", "")
    updated = issue.get("updated_at", "")
    html_url = issue.get("html_url", "")
    body_block = _wrap(issue.get("body") or "", width=100, indent=4, max_lines=25)

    header = f"#{number} [{state}] {title}"
    meta = (
        f"  Repo: {repo_full_name}\n"
        f"  By: {user} | Assignees: {assignees}\n"
        f"  Labels: {labels}\n"
        f"  Created: {created} | Updated: {updated}\n"
        f"  URL: {html_url}\n"
    )
    return f"{header}\n{meta}\n{body_block}\n"


# ---------- Main export ----------

def export_issues(cfg: ExportConfig) -> Tuple[str, Optional[str]]:
    """
    Run export and return (txt_path, jsonl_path).
    """
    token = _get_token(cfg)
    session = _session(token)

    # whoami + basic scope hint
    me_login = "unknown"
    try:
        resp = session.get(f"{cfg.api_base}/user", timeout=cfg.timeout)
        if resp.status_code == 401:
            raise RuntimeError("Unauthorized: bad token. Check GITHUB_TOKEN / .secrets / gh.")
        resp.raise_for_status()
        me_login = resp.json().get("login", "unknown")

        scopes = resp.headers.get("X-OAuth-Scopes", "")
        if cfg.verbose and scopes:
            print(f"[info] token scopes: {scopes}")
    except requests.HTTPError as e:
        if not cfg.continue_on_error:
            raise
        if cfg.verbose:
            print(f"[warn] /user failed: {e}")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
    outfile_txt = cfg.outfile or f"github_issues_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    outfile_jsonl = (outfile_txt[:-4] + ".jsonl") if (cfg.write_jsonl and outfile_txt.endswith(".txt")) else None

    out_lines: List[str] = []
    header = [
        "GitHub Issues Export",
        f"Generated: {now}",
        f"User: {me_login}",
        f"Scope: {'my-issues(' + cfg.my_filter + ')' if cfg.my_issues else ('org=' + cfg.org if cfg.org else ('owner=' + cfg.owner if cfg.owner else 'all accessible repos'))}{' repo=' + cfg.repo if cfg.repo else ''}",
        f"State: {cfg.state}",
        f"Include PRs: {cfg.include_prs}",
        f"Since: {cfg.since or '-'}",
        f"Filters: assignee={cfg.assignee or '-'} creator={cfg.creator or '-'} labels={cfg.labels or '-'} milestone={cfg.milestone or '-'}",
        "",
        "=" * 80,
        "",
    ]
    out_lines.extend(header)

    issues_for_jsonl: List[Dict] = []
    total_repos = 0
    total_issues = 0

    if cfg.my_issues:
        # Single cross-repo call
        try:
            items = _list_my_issues(session, cfg)
        except Exception as e:
            if not cfg.continue_on_error:
                raise
            if cfg.verbose:
                print(f"[error] fetching /issues failed: {e}")
            items = []

        if items:
            for it in items:
                repo_full = (it.get("repository") or {}).get("full_name", "(unknown)")
                out_lines.append(_fmt_issue_block(repo_full, it))
            issues_for_jsonl.extend(items)
            total_issues = len(items)
        else:
            out_lines.append("(No issues)")
    else:
        # Enumerate repos and fetch issues per repo
        repos = _list_repos(session, cfg)
        total_repos = len(repos)

        for idx, r in enumerate(repos, 1):
            full_name = r.get("full_name", "")
            owner_login = (r.get("owner") or {}).get("login", "")
            repo_name = r.get("name", "")

            out_lines += ["", "-" * 80, f"[{idx}/{total_repos}] Repository: {full_name}", "-" * 80, ""]

            try:
                issues = _list_repo_issues(session, cfg, owner_login, repo_name)
            except Exception as e:
                msg = f"Failed to fetch issues for {full_name}: {e}"
                out_lines.append(msg)
                if not cfg.continue_on_error:
                    raise
                if cfg.verbose:
                    print(f"[error] {msg}")
                continue

            if not issues:
                out_lines.append("(No issues)")
                continue

            for issue in issues:
                out_lines.append(_fmt_issue_block(full_name, issue))
            issues_for_jsonl.extend(issues)
            total_issues += len(issues)

    # Summary
    out_lines += [
        "",
        "=" * 80,
        f"Repositories processed: {total_repos}",
        f"Issues exported: {total_issues}",
        "=" * 80,
        "",
    ]

    # Write TXT
    with open(outfile_txt, "w", encoding="utf-8") as f:
        f.write("\n".join(out_lines))

    # Write JSONL
    if outfile_jsonl:
        try:
            with open(outfile_jsonl, "w", encoding="utf-8") as jf:
                for it in issues_for_jsonl:
                    jf.write(json.dumps(it, ensure_ascii=False) + "\n")
        except Exception as e:
            if cfg.verbose:
                print(f"[warn] Failed to write JSONL: {e}")
            outfile_jsonl = None

    return outfile_txt, outfile_jsonl
