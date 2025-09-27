Absolutely — let’s button this up and ship v1. Below is a **full, updated `README.md`** you can drop in, plus a **copy-paste command sequence** to create the GitHub repo, push the code, and publish a v0.1.0 release.

---

# Updated `README.md` (replace file)

````markdown
# GitHub Issues Exporter

Export issues from repositories you can access into a tidy `.txt`, plus `.jsonl` for automation.

- Official **GitHub REST API** (no scraping).
- **Token discovery**: `--token` → `GITHUB_TOKEN` → `.secrets` → `gh auth token`.
- **Filters**: `--since`, `--assignee`, `--creator`, `--labels`, `--milestone`, `--state`.
- **Scopes**: owner/org scoping, or target a **single repo** with `--repo`.
- **Cross-repo “my issues”** (`--my-issues`) via `GET /issues`.
- **Output**: TXT + JSONL (disable JSONL with `--no-jsonl`).
- GitHub Enterprise via `--api-base`.

## Install (editable)

```bash
pip install -e .
````

## Configure auth

Create a `.secrets` in repo root (ignored by Git):

```ini
GITHUB_TOKEN=ghp_your_token_here
```

Or export it:

```bash
export GITHUB_TOKEN=ghp_your_token_here
```

If neither is set and you use GitHub CLI, we’ll try:

```bash
gh auth token
```

## Usage

All accessible repos:

```bash
gh-issues-export
```

Only your user’s repos:

```bash
gh-issues-export --owner your-login
```

Only a specific org:

```bash
gh-issues-export --org my-org
```

A **single** repo (recommended for precision):

```bash
gh-issues-export --owner my-login --repo my-repo
# or
gh-issues-export --org my-org --repo my-repo
```

Include PRs too:

```bash
gh-issues-export --include-prs
```

Filter examples:

```bash
gh-issues-export --since 2025-01-01 --labels bug,priority:high --assignee your-login
```

Cross-repo “my issues”:

```bash
gh-issues-export --my-issues --my-filter assigned --state open --since 2025-01-01
```

GitHub Enterprise:

```bash
gh-issues-export --api-base https://github.mycompany.com/api/v3
```

Pick output path:

```bash
gh-issues-export --outfile my_issues.txt
```

Logging and behavior:

```bash
gh-issues-export --verbose
gh-issues-export --continue-on-error
gh-issues-export --no-jsonl
```

## Examples

Export a single public repo (this project’s author `thenarfer` / `cloud-starter` example):

```bash
gh-issues-export --owner thenarfer --repo cloud-starter --state all --outfile cloud_starter_issues.txt
```

## Testing

This repo ships a `sitecustomize.py` that sets `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` so pytest won’t auto-load unrelated global plugins.

```bash
# Recommended: isolated env
python -m venv .venv && source .venv/bin/activate
pip install -e .[dev]
pytest
```

(Alternatively: `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest`)

## Notes on permissions

Use a **fine-grained PAT** with:

* **Issues**: Read
* **Metadata / Repository**: Read
  (For private/org repos, you may also need org-level access; classic PAT with `repo` read works too.)

## License

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)