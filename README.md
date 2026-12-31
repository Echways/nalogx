<div align="center">

# nalogx

Асинхронный клиент для сервиса [«Мой налог»](https://lknpd.nalog.ru/). Чеки, счета и доходы в Python.

[![PyPI](https://img.shields.io/pypi/v/nalogx.svg)](https://pypi.org/project/nalogx/)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://github.com/Echways/nalogx/blob/main/pyproject.toml)

**Русский** · [English](https://github.com/Echways/nalogx/blob/main/README.en.md)

</div>

## Установка

```sh
python -m pip install nalogx
```

## Сумма чека

Два макета по 799,90 ₽. Сумму можно рассчитать без входа в кабинет.

```python
from decimal import Decimal
from nalogx import Item

work = Item("Макет", "799.90", quantity=2)
assert work.total == Decimal("1599.80")
```

## Доходы за сутки

Задайте ИНН и пароль в переменных окружения `NALOG_INN` и `NALOG_PASSWORD`. Пример выводит число записей за последние 24 часа.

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

### Вход по SMS

Задайте `NALOG_PHONE` в формате `7XXXXXXXXXX`. Замените строку с `api.login` внутри блока `async with` на эти три строки.

```python
phone = os.environ["NALOG_PHONE"]
challenge = await api.start_sms(phone)
await api.verify_sms(phone, challenge, input("Код из SMS: "))
```

Если кабинет запросит капчу, пройдите её и передайте токен в `await api.start_sms(phone, captcha_token=token)`.

## Чек для компании

**Вызов `create_receipt` регистрирует доход.** Проверьте сумму, покупателя и время продажи.

Укажите ИНН компании в `BUYER_INN`. Выполните код после входа внутри `async with`. Для физлица пропустите создание `Buyer` и аргумент `buyer`.

```python
from nalogx import Buyer, Item, print_url

items = [Item("Макет", "799.90", 2), Item("Правки", 300)]
buyer = Buyer("ООО Пример", tax_id=os.environ["BUYER_INN"])
receipt_id = await api.create_receipt(items, buyer=buyer, payment="WIRE")
link = print_url(os.environ["NALOG_INN"], receipt_id)
```

Ссылка на печать содержит ИНН продавца. Не сохраняйте её в логах. Если ответ потерялся, проверьте журнал доходов перед повторной отправкой.

## Руководства

[Справочник API](https://github.com/Echways/nalogx/blob/main/docs/ru/api.md) · [Сессии и ошибки](https://github.com/Echways/nalogx/blob/main/docs/ru/sessions.md)

---

[GPL-3.0-only](https://github.com/Echways/nalogx/blob/main/LICENSE)

Проект вдохновлён [NaloGO](https://github.com/Rusik636/nalogo) и [Nalogovich](https://github.com/Ramedon1/nalogovich).
