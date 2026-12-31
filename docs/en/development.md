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

[Open PyPI publishing settings](https://pypi.org/manage/account/publishing/) and select GitHub.
Restrict creation, modification and deletion of `v*` tags through GitHub rulesets.
Version 0.1.0 is already set. For the first release, run these commands in a clean clone
after CI passes. **The final command triggers publication on PyPI.**

```sh
git switch main &&
git pull --ff-only origin main &&
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" &&
test "$(uv version --short)" = "0.1.0" &&
git tag -a v0.1.0 HEAD -m "Release v0.1.0" &&
git push origin refs/tags/v0.1.0
```

Subsequent releases

1. Update the version in `pyproject.toml` and `uv.lock` through a PR. Wait for CI and merge into main.
2. Push a matching tag such as `v0.1.0` on the selected main commit. **This publishes the package.**
3. Check Release in Actions and the files on PyPI. The workflow verifies ancestry, version and tests before publishing.

PRs touching release.yml, pyproject.toml or uv.lock run a build without publishing. After a failure, check which files reached PyPI. Never move a published tag or overwrite release files.
