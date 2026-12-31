[nalogx](../../README.en.md) · [Русский](../ru/development.md)

# Development

```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest -q
uv build
```

CI also tests the installed wheel. Tests use mock HTTP responses and need no account credentials.

## Publishing to PyPI

Configure a [pending trusted publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) for `nalogx`, repository `Echways/nalogx`, workflow `release.yml` and environment `pypi`.

1. Update the version in `pyproject.toml` and `uv.lock` through a PR. Wait for CI and merge into main.
2. Push a matching tag such as `v0.1.0` on the selected main commit. **This publishes the package.**
3. Check Release in Actions and the files on PyPI. The workflow verifies ancestry, version and tests before publishing.

PRs touching release.yml, pyproject.toml or uv.lock run a build without publishing. After a failure, check which files reached PyPI. Never move a published tag or overwrite release files.
