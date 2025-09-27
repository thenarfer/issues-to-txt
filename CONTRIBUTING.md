# Contributing

Thanks for helping!

## Dev setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .[dev]
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest
````

## Commit style

Conventional commits are appreciated (e.g., `feat: …`, `fix: …`, `chore: …`).

## Release

* Bump `version` in `pyproject.toml`
* Tag: `git tag -a vX.Y.Z -m "vX.Y.Z"`; push: `git push --tags`
* Create GitHub Release (or `gh release create vX.Y.Z -t "vX.Y.Z" -n "…"`).