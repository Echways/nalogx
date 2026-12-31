[nalogx](../../README.md) · [English](../en/development.md)

# Разработка

```sh
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv run pytest -q
uv build
```

CI повторяет тесты после установки wheel. Для тестов не нужны секреты ФНС.

## Выпуск на PyPI

Перед первым выпуском владелец проекта добавляет
[ожидающего издателя на PyPI](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).
Проект `nalogx`, владелец GitHub `Echways`, репозиторий `nalogx`,
workflow `release.yml`, окружение `pypi`. Постоянный API-токен не нужен.

[Откройте настройки PyPI](https://pypi.org/manage/account/publishing/) и выберите GitHub.
В GitHub ограничьте создание, изменение и удаление тегов `v*` через Rulesets.
Версия 0.1.0 уже указана. Для первого выпуска из чистого клона после успешного CI
выполните команды ниже. **Последняя команда запускает публикацию на PyPI.**

```sh
git switch main &&
git pull --ff-only origin main &&
test "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" &&
test "$(uv version --short)" = "0.1.0" &&
git tag -a v0.1.0 HEAD -m "Release v0.1.0" &&
git push origin refs/tags/v0.1.0
```

Следующие выпуски

1. Обновите версию в pyproject.toml и uv.lock через PR. Дождитесь CI и слияния в main.
2. На выбранном коммите main создайте и отправьте тег вида `v0.1.0`.
   Это запускает **публичную публикацию** соответствующей версии.
3. В Actions проверьте Release и страницу версии на PyPI.
   Workflow отклоняет расхождение тега с версией и коммиты вне истории main.
   Публикация получает только проверенные архивы после тестов на всех версиях Python.

PR с изменением workflow выпуска или метаданных выполняет пробную сборку
без публикации. При сбое сначала проверьте, какие файлы уже попали на PyPI.
Не перемещайте опубликованный тег и не пытайтесь перезаписать файлы версии.
