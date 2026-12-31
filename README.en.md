<div align="center">

# nalogx

Manage receipts, invoices and income in [Мой налог](https://lknpd.nalog.ru/) with Python and asyncio.

[![PyPI](https://img.shields.io/pypi/v/nalogx.svg)](https://pypi.org/project/nalogx/)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://github.com/Echways/nalogx/blob/main/pyproject.toml)

**English** · [Русский](https://github.com/Echways/nalogx/blob/main/README.md)

</div>

## Installation

```sh
python -m pip install nalogx
```

## Receipt total

Two designs at ₽799.90 each. Calculate the total offline.

```python
from decimal import Decimal
from nalogx import Item

work = Item("Макет", "799.90", quantity=2)
assert work.total == Decimal("1599.80")
```

## Income over the last 24 hours

Set `NALOG_INN` and `NALOG_PASSWORD` in your environment. This example counts income records across all pages.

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

### Sign in by SMS

Set `NALOG_PHONE` to a number in the format `7XXXXXXXXXX`. Replace the `api.login` line inside `async with` with these three lines.

```python
phone = os.environ["NALOG_PHONE"]
challenge = await api.start_sms(phone)
await api.verify_sms(phone, challenge, input("SMS code: "))
```

If prompted, complete the CAPTCHA and pass its token to `await api.start_sms(phone, captcha_token=token)`.

## Issue a receipt to a company

**Calling `create_receipt` registers income.** Check the amount, buyer and sale time first.

Set `BUYER_INN` to the company’s tax ID. Run this inside `async with` after signing in. For an individual, skip the `Buyer` line and omit the `buyer` argument.

```python
from nalogx import Buyer, Item, print_url

items = [Item("Макет", "799.90", 2), Item("Правки", 300)]
buyer = Buyer("ООО Пример", tax_id=os.environ["BUYER_INN"])
receipt_id = await api.create_receipt(items, buyer=buyer, payment="WIRE")
link = print_url(os.environ["NALOG_INN"], receipt_id)
```

The print link contains the seller’s tax ID. Keep it out of logs. If the response is lost, check the income log before trying again.

## Guides

[API reference](https://github.com/Echways/nalogx/blob/main/docs/en/api.md) · [Sessions and errors](https://github.com/Echways/nalogx/blob/main/docs/en/sessions.md)

---

[GPL-3.0-only](https://github.com/Echways/nalogx/blob/main/LICENSE)

Inspired by [NaloGO](https://github.com/Rusik636/nalogo) and [Nalogovich](https://github.com/Ramedon1/nalogovich).
