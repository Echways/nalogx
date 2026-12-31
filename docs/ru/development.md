[nalogx](../../README.ru.md) · [English](../en/development.md)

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

1. Обновите версию в pyproject.toml и uv.lock через PR. Дождитесь CI и слияния в main.
2. На выбранном коммите main создайте и отправьте тег вида `v0.1.0`.
   Это запускает **публичную публикацию** соответствующей версии.
3. В Actions проверьте Release и страницу версии на PyPI.
   Workflow отклоняет расхождение тега с версией и коммиты вне истории main.
   Публикация получает только проверенные архивы после тестов на всех версиях Python.

PR с изменением workflow выпуска или метаданных выполняет пробную сборку
без публикации. При сбое сначала проверьте, какие файлы уже попали на PyPI.
Не перемещайте опубликованный тег и не пытайтесь перезаписать файлы версии.
