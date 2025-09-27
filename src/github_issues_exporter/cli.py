from __future__ import annotations

import argparse
from .core import ExportConfig, export_issues


def _args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Export GitHub issues to TXT (+ JSONL).")
    # Scope
    p.add_argument("--owner", help="Only include repositories where owner login equals this value.")
    p.add_argument("--org", help="Only include repositories under this organization.")
    p.add_argument("--repo", help="Only include a specific repository name under --owner or --org.")
    p.add_argument("--my-issues", action="store_true", help="Use cross-repo /issues endpoint for the authenticated user.")
    p.add_argument("--my-filter", default="assigned", choices=["assigned", "created", "mentioned", "subscribed", "all"],
                   help="Filter for --my-issues scope (default: assigned).")

    # API + auth
    p.add_argument("--api-base", default=None, help="GitHub API base URL (default: https://api.github.com)")
    p.add_argument("--token", help="Explicit token override (beats env/.secrets/gh).")
    p.add_argument("--secrets-file", default=".secrets", help="Path to .secrets with GITHUB_TOKEN=...")

    # Issue filters
    p.add_argument("--state", choices=["open", "closed", "all"], default="all", help="Issue state to export.")
    p.add_argument("--include-prs", action="store_true", help="Include pull requests as well as issues.")
    p.add_argument("--since", help="ISO date (YYYY-MM-DD) or datetime; only issues updated since.")
    p.add_argument("--assignee", help="Filter by assignee (login or 'none' or '*').")
    p.add_argument("--creator", help="Filter by creator login.")
    p.add_argument("--labels", help="Comma-separated labels (exact names).")
    p.add_argument("--milestone", help="Milestone number or 'none' or '*'.")
    p.add_argument("--max-repos", type=int, help="Optional cap on number of repos to process.")

    # Output / behavior
    p.add_argument("--outfile", help="Output TXT path (JSONL written alongside unless --no-jsonl).")
    p.add_argument("--no-jsonl", action="store_true", help="Do not write a JSONL file.")
    p.add_argument("--timeout", type=float, default=30.0, help="HTTP timeout in seconds.")
    p.add_argument("--continue-on-error", action="store_true", help="Continue on repo/API errors and summarize.")
    p.add_argument("--verbose", action="store_true", help="Verbose logging to stderr.")

    return p.parse_args()


def main() -> None:
    args = _args()
    cfg = ExportConfig(
        api_base=(args.api_base or "https://api.github.com").rstrip("/"),
        state=args.state,
        include_prs=args.include_prs,
        owner=args.owner,
        org=args.org,
        repo=args.repo,
        outfile=args.outfile,
        timeout=args.timeout,
        max_repos=args.max_repos,
        secrets_file=args.secrets_file,
        token=args.token,
        since=args.since,
        assignee=args.assignee,
        creator=args.creator,
        labels=args.labels,
        milestone=args.milestone,
        my_issues=args.my_issues,
        my_filter=args.my_filter,
        write_jsonl=not args.no_jsonl,
        continue_on_error=args.continue_on_error,
        verbose=args.verbose,
    )
    txt, jsonl = export_issues(cfg)
    if jsonl:
        print(f"✅ Done. Wrote issues to: {txt} and {jsonl}")
    else:
        print(f"✅ Done. Wrote issues to: {txt}")


if __name__ == "__main__":
    main()
