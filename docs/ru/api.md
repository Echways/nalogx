[nalogx](../../README.md) · [English](../en/api.md)

# Справочник API

[Вход](#вход) · [Запросы](#запросы) · [Доходы](#доходы) · [Позиции](#позиции) · [Чеки](#чеки) · [Счета](#счета) · [Ошибки](#ошибки) · [Хранение сессии](sessions.md)

Для первого запуска установите пакет командой `python -m pip install nalogx`. Нужен Python 3.10 или новее. Для расчёта стоимости достаточно `Item`. Вход понадобится только для работы с кабинетом.

## Вход

Задайте `NALOG_INN` и `NALOG_PASSWORD` в окружении. Пример проверяет доступ к профилю без вывода персональных данных. В приложении с запущенным циклом событий вызовите `await main()` вместо `asyncio.run(main())`.

```python
import asyncio
import os
from nalogx import Client


async def main():
    async with Client(timeout=15) as api:
        seller = os.environ["NALOG_INN"]
        await api.login(seller, os.environ["NALOG_PASSWORD"])
        profile = await api.profile()
        print("Профиль получен")


if __name__ == "__main__":
    asyncio.run(main())
```

Фрагменты ниже выполняйте внутри `async with` после входа. Примеры с записью меняют данные реального кабинета. Подставляйте свои значения и запускайте только нужную операцию.

| Интерфейс | Что передать и что вернётся |
| --- | --- |
| `Client(session=None, *, timeout=15, transport=None)` | Один клиент на аккаунт и цикл asyncio. Тайм-аут в секундах на сетевую операцию. Для автономных тестов можно передать `httpx.MockTransport` |
| `await api.login(tax_id, password)` | ИНН продавца строкой из 12 цифр и пароль. Возвращает `Session` |
| `await api.start_sms(phone, *, captcha_token=None)` | Отправляет SMS на номер вида `79000000000`. Возвращает строку `challenge`. Если нужна капча, передайте её токен |
| `await api.verify_sms(phone, challenge, code)` | Тот же телефон, строка из предыдущего шага и код строкой, чтобы сохранить начальные нули. Возвращает `Session` |
| `api.session` | Текущая сессия или `None`. Для восстановления передайте `Session(token, device_id, refresh_token=None)` в `Client` вместо нового входа |
| `await api.refresh()` | Обновляет сессию и возвращает её. Требуется токен обновления. Сохраните новое значение в защищённом хранилище |
| `await api.aclose()` | Закрывает соединения. При выходе из контекстного менеджера вызывается автоматически |

Для входа по SMS замените вызов `login` следующим фрагментом. Для смены аккаунта создайте новый клиент.

```python
phone = os.environ["NALOG_PHONE"]
challenge = await api.start_sms(phone)
await api.verify_sms(phone, challenge, input("Код из SMS: "))
```

## Запросы

Звёздочка в сигнатуре отделяет именованные аргументы. Например, пишите `await api.incomes(limit=10)`. У методов создания документов именованные параметры начинаются после `items`.

Используйте `await` для запросов и `async for` для `iter_incomes`. Имена полей совпадают с API. Дробные числа возвращаются как `Decimal`.

| Вызов | Результат или действие |
| --- | --- |
| `api.profile()`, `api.taxes()` | Словарь профиля или начислений |
| `api.payment_types()` | Список словарей с реквизитами |
| `api.create_receipt(items, buyer=None, payment="CASH", sold_at=None)` | Регистрирует доход и возвращает строковый идентификатор чека |
| `print_url(tax_id, receipt_id)` | Формирует ссылку на печать без запроса и без `await` |
| `api.incomes(start=…, end=…, offset=0, limit=50)` | Страница с `content` и `hasMore`, от новых к старым |
| `api.iter_incomes(start=…, end=…, limit=50)` | Асинхронный итератор по записям. Даты необязательны, со смещением UTC |
| `api.receipt(tax_id, receipt_id)` | Данные чека по ИНН продавца и идентификатору |
| `api.cancel_receipt(receipt_id, Reason.ERROR)` | Аннулирует ошибочный чек. Для возврата используйте Reason.REFUND из nalogx |
| `api.create_invoice(items, phone=…, bank=…, buyer=…)` | Выставляет счёт. Укажите телефон получателя в формате 7XXXXXXXXXX и название банка. Возвращает словарь с id, сохраняя исходное поле invoiceId при его наличии |
| `api.invoice(invoice_id)` | Получает данные и статус счёта по номеру |
| `api.approve_invoice(invoice_id)` | Отмечает счёт оплаченным |
| `api.cancel_invoice(invoice_id)` | Аннулирует счёт |

## Доходы

Для одного экрана используйте `incomes`, для всей выгрузки — `iter_incomes`. Оба метода принимают необязательные `start` и `end` типа `datetime` с часовым поясом. Начало должно быть не позже конца. Порядок сравнивается по UTC.

```python
from datetime import datetime, timedelta, timezone

end = datetime.now(timezone.utc)
start = end - timedelta(days=7)
page = await api.incomes(start=start, end=end, offset=0, limit=20)
rows = page["content"]
if page["hasMore"] and rows:
    next_page = await api.incomes(start=start, end=end, offset=len(rows), limit=20)
```

`offset` — число пропущенных записей от нуля, `limit` — положительный целый размер страницы. Следующее смещение увеличивайте на число фактически полученных записей. Сырой ответ `incomes` проверяется только на тип словаря. Итератор дополнительно проверяет структуру страницы и остановится с ошибкой, если сервер обещает продолжение при пустом списке.

```python
count = 0
async for row in api.iter_incomes(start=start, end=end, limit=50):
    count += 1
print(count)
```

Пустая последняя страница завершит обход. Если записей нет, пример выведет ноль.
При изменении списка во время обхода смещение может сдвинуться.
При повторе страницы или несовпадении `currentOffset` итератор
вызывает `ProtocolError`. Для выгрузок фиксируйте конец периода и сверяйте идентификаторы.

## Позиции

`Item(name, price, quantity=1)` задаёт одну позицию чека или счёта.

- Название от 3 до 256 единиц UTF-16 после удаления пробелов по краям.
- Цена в рублях от одной копейки, до 18 цифр перед точкой. Передайте строку, целое число или `Decimal`. Доли копейки и `float` не принимаются.
- Количество — целое число от 1. Свойство `item.total` возвращает сумму в рублях с точностью до копейки.

Строка цены принимает цифры и необязательную дробную часть через точку. Для 79 рублей 90 копеек подойдут `"79.90"` и `Decimal("79.90")`. Значения `"79,90"`, `79.9`, `"0.001"` вызовут ошибку. Эмодзи вроде 😀 занимает две единицы UTF-16.

```python
from decimal import Decimal
from nalogx import Buyer, Item

items = [Item("Макет", "799.90", 2), Item("Правки", 300)]
assert sum(item.total for item in items) == Decimal("1899.80")
buyer = Buyer("ООО Пример", tax_id=os.environ["BUYER_INN"])
```

Список нужен непустой. Если элемент имеет неверный тип, сообщение укажет индекс с нуля. У `Buyer` и `Item` удаляются пробелы по краям названия. Оба объекта неизменяемы.

## Чеки

`await api.create_receipt(items, buyer=buyer, payment="WIRE")` регистрирует доход и возвращает идентификатор чека. Для физлица опустите `buyer`.

Для ИП передайте 12 цифр ИНН, для российской организации 10.
Проверяется формат, без проверки контрольных цифр.
Для иностранной организации используйте `Buyer("Example", foreign=True)`.
Способ оплаты — `CASH` по умолчанию или `WIRE`.
По умолчанию используется текущее локальное время процесса со смещением UTC.
Для другой даты передайте `sold_at` с часовым поясом.
Например, `sold_at=datetime.fromisoformat("2026-01-01T00:30:00+03:00")` сохраняет московское время и дату продажи даже на сервере в UTC.
Ссылка на печать содержит ИНН и идентификатор чека. Не пишите её в логи.

**Запись в кабинете.** Следующий пример создаёт один чек из позиций выше. Сохраните строковый идентификатор сразу после создания. Для повторного получения документа достаточно вызова `receipt`.

```python
from nalogx import print_url

receipt_id = await api.create_receipt(items, buyer=buyer, payment="WIRE")
link = print_url(seller, receipt_id)
document = await api.receipt(seller, receipt_id)
```

`print_url` строит строку локально и не проверяет наличие чека. В обоих вызовах нужен ИНН **продавца**. Идентификатор допускает латинские буквы ASCII, цифры, дефис и подчёркивание.

Для аннулирования импортируйте `from nalogx import Reason` и вызовите `await api.cancel_receipt(receipt_id, Reason.ERROR)` при ошибке оформления либо передайте `Reason.REFUND` при возврате. Результат — словарь ответа. Выберите одну причину.

## Счета

**Запись в кабинете.** Для выставления счёта по телефону используйте те же позиции и покупателя. В `NALOG_PHONE` укажите номер получателя без плюса и пробелов, в `NALOG_BANK` — непустое название банка.

```python
invoice = await api.create_invoice(
    items, phone=os.environ["NALOG_PHONE"], bank=os.environ["NALOG_BANK"], buyer=buyer
)
invoice_id = invoice["id"]
details = await api.invoice(invoice_id)
```

Номер счёта — целое число от 1. Если сервер вернул и `id`, и `invoiceId`, они должны совпасть. При отсутствии корректного номера клиент вызовет `ProtocolError`. Проверьте список счетов в кабинете перед повторной отправкой.

После проверки статуса выберите нужное действие. Оба метода возвращают словарь.

- Подтвердить оплату — `await api.approve_invoice(invoice_id)`.
- Аннулировать счёт — `await api.cancel_invoice(invoice_id)`.

## Ошибки

Ориентируйтесь на класс исключения и HTTP-статус. Текст диагностики на английском может меняться. Для общей обработки ошибок клиента используйте `nalogx.Error`. Ошибки аргументов `ValueError` и `TypeError` обрабатывайте отдельно.

```python
from nalogx import ApiError, AuthError, NetworkError, ProtocolError

try:
    profile = await api.profile()
except AuthError:
    print("Проверьте сессию и выполните вход в новом клиенте")
except ApiError as exc:
    print("HTTP", exc.status)
    if exc.status in (429, 503):
        print("Retry-After", exc.retry_after)
except NetworkError:
    print("Проверьте соединение")
except ProtocolError:
    print("Не удалось разобрать ответ сервиса")
```

| Диагностика | Как действовать |
| --- | --- |
| `Sign in first` | Проверьте `api.session`. Если сессия потеряна после обновления, создайте новый клиент и войдите заново |
| `Use a timezone-aware datetime` | Передайте дату со смещением, например `datetime.now(timezone.utc)` |
| `Repeated income page` | Остановите выгрузку и сверьте уже полученные идентификаторы перед перезапуском |
| HTTP 401 | При наличии токена обновления клиент может один раз повторить чтение. Если ошибка дошла до приложения, проверьте сессию |
| HTTP 429 или 503 | `retry_after` содержит строку с секундами, HTTP-дату или `None`. Ограничьте число повторов чтения |

**Клиент не повторяет POST автоматически.** При тайм-ауте, отмене задачи или неожиданном ответе операция могла пройти. Сверьте время, сумму и покупателя в журнале доходов или проверьте статус счёта. Если результат неясен, оставьте операцию на ручную проверку. [Подробнее о восстановлении](sessions.md).
