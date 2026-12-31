<div align="center">

# nalogx

**An async Python client for [Мой налог](https://lknpd.nalog.ru/).**

Read income records, register receipts and issue invoices from an asyncio application.

**English** · [Русский](https://github.com/Echways/nalogx/blob/main/README.md)

[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://github.com/Echways/nalogx/blob/main/pyproject.toml)
[![CI](https://github.com/Echways/nalogx/actions/workflows/ci.yml/badge.svg)](https://github.com/Echways/nalogx/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-GPL--3.0-blue)](https://github.com/Echways/nalogx/blob/main/LICENSE)

</div>

## Why nalogx

- Sign in with an INN and password or an SMS code. Restore a saved session between runs.
- Iterate over income records without tracking offsets. The client retries a read once after refreshing an expired token.
- Calculate totals in kopecks. The client never automatically retries a write.

This unofficial integration is tested with mock HTTP responses. Compatibility with a live account remains unverified.

## Installation

For Python 3.10 or later, once published on PyPI

```sh
python -m pip install nalogx
```

To install from source, run this from the repository root

```sh
python -m pip install .
```

## Quick start

Check a total offline.

```python
from decimal import Decimal
from nalogx import Item

work = Item("Макет", "799.90", quantity=2)
assert work.total == Decimal("1599.80")
```

Item names must contain 3 to 256 UTF-16 code units after trimming. Most letters count as one unit and 😀 counts as two.

Pass the unit price in rubles as a decimal string, integer or `Decimal`. Prices start at one kopeck and allow up to 18 digits before the decimal point. Trailing zeros are fine. Floats, fractions of a kopeck and non-positive or fractional quantities are rejected.

## First read

Set `NALOG_INN` and `NALOG_PASSWORD` to your personal account credentials. This example prints the number of records in the last 24 hours.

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

For SMS login, replace the login line with these three lines. The first call sends an SMS.

```python
phone = os.environ["NALOG_PHONE"]  # 7 followed by ten digits, no plus sign
challenge = await api.start_sms(phone)
await api.verify_sms(phone, challenge, input("SMS code: "))
```

If a CAPTCHA is required, pass the token obtained after completing it via `await api.start_sms(phone, captcha_token=token)`. The SDK does not solve CAPTCHAs.

## Create a receipt

**This registers real income.** Check the amount, buyer and sale time first. Inside the signed-in block, use the seller’s INN for the print link and the buyer’s INN for the sale. Omit `buyer` for an individual.

```python
from nalogx import Buyer, Item, print_url

items = [Item("Макет", "799.90", 2), Item("Правки", 300)]
buyer = Buyer("ООО Пример", tax_id=os.environ["BUYER_INN"])
receipt_id = await api.create_receipt(items, buyer=buyer, payment="WIRE")
link = print_url(os.environ["NALOG_INN"], receipt_id)
```

Keep the link out of logs. If the response is lost, check the income log before trying again.

## Documentation

| Guide | Topics |
| --- | --- |
| [API reference](https://github.com/Echways/nalogx/blob/main/docs/en/api.md) | Income, receipts, buyers and invoices |
| [Sessions and recovery](https://github.com/Echways/nalogx/blob/main/docs/en/sessions.md) | Token rotation, errors and interrupted writes |
| [Development](https://github.com/Echways/nalogx/blob/main/docs/en/development.md) | Tests, builds and releases |

## License

[GPL-3.0-only](https://github.com/Echways/nalogx/blob/main/LICENSE)

Inspired by [NaloGO](https://github.com/Rusik636/nalogo) and [Nalogovich](https://github.com/Ramedon1/nalogovich).
