<div align="center">

# nalogx

**Асинхронный Python-клиент для [кабинета «Мой налог»](https://lknpd.nalog.ru/).**

Получайте доходы за период, формируйте чеки и выставляйте счета из приложения на asyncio.

**Русский** · [English](https://github.com/Echways/nalogx/blob/main/README.en.md)

[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://github.com/Echways/nalogx/blob/main/pyproject.toml)
[![CI](https://github.com/Echways/nalogx/actions/workflows/ci.yml/badge.svg)](https://github.com/Echways/nalogx/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-GPL--3.0-blue)](https://github.com/Echways/nalogx/blob/main/LICENSE)

</div>

## Зачем нужен nalogx

- Входите по ИНН и паролю или по SMS. Между запусками можно восстановить сессию.
- Перебирайте доходы без ручного расчёта смещений. После обновления токена клиент однократно повторит чтение.
- Рассчитывайте суммы в копейках. Клиент не повторяет запись автоматически.

Интеграция неофициальная. Тесты имитируют HTTP. Совместимость с действующим кабинетом пока не проверена.

## Установка

Для Python 3.10 и новее после публикации на PyPI

```sh
python -m pip install nalogx
```

Для установки из исходников выполните в корне репозитория

```sh
python -m pip install .
```

## Быстрый старт

Проверьте расчёт без сети.

```python
from decimal import Decimal
from nalogx import Item

work = Item("Макет", "799.90", quantity=2)
assert work.total == Decimal("1599.80")
```

Название позиции после удаления пробелов по краям должно занимать от 3 до 256 единиц UTF-16. Кириллическая буква занимает одну единицу, символ 😀 занимает две.

Цена за единицу задаётся в рублях строкой с точкой, целым числом или
`Decimal`. От одной копейки до 18 цифр перед точкой. Лишние нули допустимы.
Клиент отклоняет float, доли копейки и неположительные количества.
Количество целое. Итог считается в копейках независимо от контекста Decimal.

## Первый запрос без записи дохода

Передайте ИНН и пароль ЛК физлица через переменные окружения
`NALOG_INN` и `NALOG_PASSWORD`. Пример выводит только число записей за сутки.

```python
import asyncio
import os
from datetime import datetime, timedelta, timezone

from nalogx import Client


async def main():
    async with Client() as api:
        await api.login(os.environ["NALOG_INN"], os.environ["NALOG_PASSWORD"])
        end = datetime.now(timezone.utc)
        count = 0
        async for _ in api.iter_incomes(start=end - timedelta(days=1), end=end):
            count += 1
        print(count)


if __name__ == "__main__":
    asyncio.run(main())
```

Для SMS замените строку входа внутри блока на следующие три строки.
Первый запрос инициирует отправку сообщения.

```python
phone = os.environ["NALOG_PHONE"]  # 7 и ещё 10 цифр, без плюса
challenge = await api.start_sms(phone)
await api.verify_sms(phone, challenge, input("Код из SMS: "))
```

Если кабинет требует капчу, передайте полученный после её прохождения токен через `await api.start_sms(phone, captcha_token=token)`. Клиент сам капчу не проходит.

## Чек и печать

Следующие фрагменты выполняются внутри авторизованного блока.
**create_receipt регистрирует реальный доход.** Проверьте сумму, покупателя
и время продажи перед вызовом. Для физлица опустите buyer.

```python
from nalogx import Buyer, Item, print_url

items = [Item("Макет", "799.90", 2), Item("Правки", 300)]
buyer = Buyer("ООО Пример", tax_id=os.environ["BUYER_INN"])
receipt_id = await api.create_receipt(items, buyer=buyer, payment="WIRE")
link = print_url(os.environ["NALOG_INN"], receipt_id)
```

Не пишите ссылку в логи. Если ответ потерялся, перед повторной попыткой сверьте журнал доходов.

## Документация

| Руководство | Темы |
| --- | --- |
| [Справочник API](https://github.com/Echways/nalogx/blob/main/docs/ru/api.md) | Доходы, чеки, покупатели и счета |
| [Сессия и восстановление](https://github.com/Echways/nalogx/blob/main/docs/ru/sessions.md) | Обновление токена, ошибки и прерванные записи |
| [Разработка](https://github.com/Echways/nalogx/blob/main/docs/ru/development.md) | Тесты, сборка и выпуск |

## Лицензия

[GPL-3.0-only](https://github.com/Echways/nalogx/blob/main/LICENSE)

Проект вдохновлён [NaloGO](https://github.com/Rusik636/nalogo) и [Nalogovich](https://github.com/Ramedon1/nalogovich).
