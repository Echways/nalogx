import asyncio
import json
from dataclasses import FrozenInstanceError
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext

import httpx
import pytest

from nalogx import (
    ApiError,
    AuthError,
    Buyer,
    Client,
    Item,
    NetworkError,
    ProtocolError,
    Reason,
    Session,
    print_url,
)

SESSION = Session("old", "device", "rotate")
INN = "123456789012"


def client(handler):
    return Client(SESSION, transport=httpx.MockTransport(handler))


@pytest.mark.parametrize(
    "price",
    [
        0,
        -1,
        True,
        0.1,
        "1.011",
        "-1",
        "1,5",
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("1e-20000000"),
    ],
)
def test_bad_price(price):
    with pytest.raises((ValueError, TypeError)):
        Item("Услуга", price)


@pytest.mark.parametrize("quantity", [True, 1.0, 0, -1])
def test_bad_quantity(quantity):
    with pytest.raises(ValueError):
        Item("Дизайн", 1, quantity)


def test_precision():
    with localcontext() as ctx:
        ctx.prec = 2
        item = Item("Дизайн", Decimal("12.340"), 3)
        assert item.total == Decimal("37.02")
        with pytest.raises(FrozenInstanceError):
            item.price = 1
    with pytest.raises(ValueError):
        Item(" ", 1)
    assert repr(SESSION) == "Session()"


async def test_receipt():
    requests = []

    def handler(req):
        requests.append(req)
        return httpx.Response(200, json={"approvedReceiptUuid": "id-1"})

    async with client(handler) as api:
        when = datetime(2026, 1, 1, tzinfo=timezone.utc)
        rid = await api.create_receipt(
            [Item("Дизайн", "0.1", 3), Item("Правки", "0.20")],
            buyer=Buyer("ИП", INN),
            payment="WIRE",
            sold_at=when,
        )
        assert (
            print_url(INN, rid)
            == f"https://lknpd.nalog.ru/api/receipt/{INN}/id-1/print"
        )
        await api.receipt(INN, rid)
        await api.cancel_receipt(rid, Reason.REFUND)
    assert [r.url.path for r in requests] == [
        "/api/v1/income",
        f"/api/v1/receipt/{INN}/id-1/json",
        "/api/v1/cancel",
    ]
    data = json.loads(requests[0].content)
    assert data["totalAmount"] == "0.50"
    assert data["operationTime"] == when.isoformat()
    assert data["services"][0] == {"name": "Дизайн", "quantity": 3, "amount": "0.10"}
    assert data["paymentType"] == "WIRE"
    assert data["client"] == {
        "inn": INN,
        "displayName": "ИП",
        "incomeType": "FROM_LEGAL_ENTITY",
    }
    assert data["ignoreMaxTotalIncomeRestriction"] is False
    assert json.loads(requests[-1].content)["comment"] == "Чек возвращен"


async def test_before_send():
    async with client(lambda r: pytest.fail("unexpected request")) as api:
        for items in ([], [Item("Дизайн", 1)]):
            with pytest.raises(ValueError):
                await api.create_receipt(
                    items, sold_at=datetime.now() if items else None
                )
        with pytest.raises(ValueError):
            await api.receipt(INN, "../auth")
        with pytest.raises(ValueError):
            Buyer("A")
        with pytest.raises(AuthError):
            await api.login(INN, "password")


@pytest.mark.parametrize("failure", [401, 429, 503, "timeout", "html", "missing"])
async def test_never_replay(failure):
    calls = []

    def handler(req):
        calls.append(req)
        if failure == "timeout":
            raise httpx.ReadTimeout("secret")
        if failure == "html":
            return httpx.Response(200, text="secret")
        if failure == "missing":
            return httpx.Response(200, json={})
        return httpx.Response(failure, text="secret")

    async with client(handler) as api:
        with pytest.raises((ApiError, NetworkError, ProtocolError)) as exc:
            await api.create_receipt([Item("Дизайн", 1)])
        assert "secret" not in str(exc.value)
        assert len(calls) == 1


async def test_refresh():
    refreshed = []
    ready = asyncio.Event()
    stale = []

    async def handler(req):
        if req.url.path == "/api/v1/auth/token":
            assert "authorization" not in req.headers
            data = json.loads(req.content)
            assert data["refreshToken"] == "rotate"
            assert data["deviceInfo"]["sourceDeviceId"] == "device"
            refreshed.append(req)
            await asyncio.sleep(0)
            return httpx.Response(200, json={"token": "next", "refreshToken": "new"})
        if req.headers["authorization"] == "Bearer old":
            stale.append(req)
            if len(stale) == 8:
                ready.set()
            await asyncio.wait_for(ready.wait(), 2)
            return httpx.Response(401)
        assert req.headers["authorization"] == "Bearer next"
        return httpx.Response(200, json={"value": 0.1})

    async with client(handler) as api:
        assert (
            await asyncio.gather(*(api.profile() for _ in range(8)))
            == [{"value": Decimal("0.1")}] * 8
        )
        assert api.session == Session("next", "device", "new")
        assert len(refreshed) == 1


async def test_pagination():
    def handler(req):
        offset = int(req.url.params["offset"])
        assert offset in (0, 1)
        return httpx.Response(
            200, json={"content": [{"id": offset}], "hasMore": offset == 0}
        )

    async with client(handler) as api:
        assert [x["id"] async for x in api.iter_incomes()] == [0, 1]
    async with client(
        lambda r: httpx.Response(200, json={"hasMore": True, "content": []})
    ) as api:
        with pytest.raises(ProtocolError):
            await anext(api.iter_incomes())


@pytest.mark.parametrize("sms", [True, False])
async def test_login(sms):
    def handler(req):
        data = json.loads(req.content)
        if req.url.path == "/api/v2/auth/challenge/sms/start":
            assert data["phone"] == "79000000000"
            return httpx.Response(200, json={"challengeToken": "challenge"})
        if sms:
            assert req.url.path == "/api/v1/auth/challenge/sms/verify"
            assert data["code"] == "0123" and data["challengeToken"] == "challenge"
        else:
            assert req.url.path == "/api/v1/auth/lkfl"
            assert data["username"] == INN
        return httpx.Response(200, json={"token": "access"})

    async with Client(transport=httpx.MockTransport(handler)) as api:
        with pytest.raises(AuthError):
            await api.profile()
        if sms:
            challenge = await api.start_sms("79000000000")
            await api.verify_sms("79000000000", challenge, "0123")
        else:
            await api.login(INN, "password")
        assert api.session.token == "access"


async def test_invoices():
    paths = []

    def handler(req):
        paths.append(req.url.path)
        if req.method == "GET":
            return httpx.Response(200, json=[{"favorite": True}])
        if req.url.path.endswith("/invoice"):
            data = json.loads(req.content)
            assert data["totalAmount"] == "19.98"
            assert data["services"][0]["serviceNumber"] == 0
            assert data["clientType"] == "FROM_FOREIGN_AGENCY"
        return httpx.Response(200, json={"id": 7})

    async with client(handler) as api:
        assert (await api.payment_types())[0]["favorite"]
        invoice = await api.create_invoice(
            [Item("Услуга", "9.99", 2)],
            phone="79000000000",
            bank="Bank",
            buyer=Buyer("A", foreign=True),
        )
        await api.approve_invoice(invoice["id"])
        await api.cancel_invoice(8)
    assert paths == [
        "/api/v1/" + p
        for p in (
            "payment-type/table",
            "invoice",
            "invoice/7/approve",
            "invoice/8/cancel",
        )
    ]


@pytest.mark.parametrize(
    "failure", [httpx.ReadTimeout("timeout"), asyncio.CancelledError()]
)
async def test_lost_rotation(failure):
    calls = []

    def handler(req):
        calls.append(req)
        raise failure

    async with client(handler) as api:
        with pytest.raises((NetworkError, asyncio.CancelledError)):
            await api.refresh()
        assert api.session is None
        with pytest.raises(AuthError):
            await api.refresh()
        with pytest.raises(AuthError):
            await api.login(INN, "password")
        assert len(calls) == 1


async def test_second_401_stops():
    calls = []

    def handler(req):
        calls.append(req.method)
        if req.method == "POST":
            return httpx.Response(200, json={"token": "new"})
        return httpx.Response(401)

    async with client(handler) as api:
        with pytest.raises(ApiError) as error:
            await api.taxes()
        assert error.value.status == 401
        assert calls == ["GET", "POST", "GET"]


@pytest.mark.parametrize("metadata", [{}, {"currentOffset": 0}])
async def test_stalled_page(metadata):
    page = {"content": [{"id": 42}], "hasMore": True, **metadata}
    async with client(lambda req: httpx.Response(200, json=page)) as api:
        rows = api.iter_incomes()
        row = await anext(rows)
        assert row == {"id": 42}
        row.clear()
        with pytest.raises(ProtocolError):
            await anext(rows)


@pytest.mark.parametrize(
    "result", [{}, {"invoiceId": False}, {"id": 1, "invoiceId": 2}, {"id": 0}]
)
async def test_ambiguous_invoice(result):
    calls = []

    def handler(req):
        calls.append(req)
        return httpx.Response(200, json=result)

    async with client(handler) as api:
        with pytest.raises(ProtocolError):
            await api.create_invoice([Item("Услуга", 1)], phone="79000000000", bank="B")
        assert len(calls) == 1


async def test_invoice_id():
    async with client(lambda req: httpx.Response(200, json={"invoiceId": 9})) as api:
        invoice = await api.create_invoice(
            [Item("Услуга", 1)], phone="79000000000", bank="B"
        )
        assert invoice["invoiceId"] == invoice["id"] == 9


async def test_invalid_sale_time():
    async with client(lambda req: pytest.fail("unexpected request")) as api:
        with pytest.raises(ValueError):
            await api.create_receipt([Item("Услуга", 1)], sold_at="")


@pytest.mark.parametrize("value", ["1e99999999999999999999999", "NaN"])
async def test_invalid_refresh_json(value):
    body = '{"token":"new","extra":' + value + "}"
    async with client(lambda req: httpx.Response(200, text=body)) as api:
        with pytest.raises(ProtocolError):
            await api.refresh()
        assert api.session is None


async def test_write_waits_for_rotation():
    entered = asyncio.Event()
    release = asyncio.Event()
    writes = []

    async def handler(req):
        if req.url.path.endswith("/token"):
            entered.set()
            await release.wait()
            return httpx.Response(200, json={"token": "new"})
        writes.append(req.headers["authorization"])
        return httpx.Response(200, json={})

    async with client(handler) as api:
        refresh = asyncio.create_task(api.refresh())
        await asyncio.wait_for(entered.wait(), 2)
        write = asyncio.create_task(api.cancel_invoice(1))
        await asyncio.sleep(0)
        release.set()
        await asyncio.gather(refresh, write)
    assert writes == ["Bearer new"]


async def test_page_cycle():
    def handler(req):
        offset = int(req.url.params["offset"])
        return httpx.Response(
            200, json={"content": [{"id": offset % 2}], "hasMore": True}
        )

    async with client(handler) as api:
        rows = api.iter_incomes()
        assert await anext(rows) == {"id": 0}
        assert await anext(rows) == {"id": 1}
        with pytest.raises(ProtocolError):
            await anext(rows)


async def test_fold_interval():
    from zoneinfo import ZoneInfo

    zone = ZoneInfo("America/New_York")
    early = datetime(2025, 11, 2, 1, 45, tzinfo=zone)
    late = early.replace(minute=15, fold=1)
    async with client(lambda req: httpx.Response(200, json={})) as api:
        with pytest.raises(ValueError):
            await api.incomes(start=late, end=early)
        assert await api.incomes(start=early, end=late) == {}


async def test_rejected_access_only_session():
    async with Client(
        Session("old", "device"),
        transport=httpx.MockTransport(lambda req: httpx.Response(401)),
    ) as api:
        with pytest.raises(ApiError):
            await api.profile()
        with pytest.raises(AuthError):
            await api.profile()


async def test_no_sms_after_login():
    async with client(lambda req: pytest.fail("unexpected SMS")) as api:
        with pytest.raises(AuthError):
            await api.start_sms("79000000000")


async def test_income_period_on_wire():
    start = datetime.fromisoformat("2026-01-01T00:00:00+03:00")
    end = datetime.fromisoformat("2026-02-01T00:00:00+03:00")

    def handler(req):
        assert req.method == "GET"
        assert str(req.url).split("?")[0] == "https://lknpd.nalog.ru/api/v1/incomes"
        assert req.headers["authorization"] == "Bearer old"
        assert dict(req.url.params) == {
            "from": start.isoformat(),
            "to": end.isoformat(),
            "limit": "10",
            "offset": "0",
            "sortBy": "operation_time:desc",
        }
        return httpx.Response(200, json={"content": [], "hasMore": False})

    async with client(handler) as api:
        rows = api.iter_incomes(start=start, end=end, limit=10)
        assert [row async for row in rows] == []


@pytest.mark.parametrize("captcha", [None, "challenge-proof"])
async def test_sms_start_payload(captcha):
    def handler(req):
        assert req.method == "POST"
        expected = {
            "phone": "79000000000",
            "requireTpToBeActive": True,
            "deviceData": {"sourceType": "WEB"},
        }
        if captcha:
            expected["captchaToken"] = captcha
        assert json.loads(req.content) == expected
        return httpx.Response(200, json={"challengeToken": "challenge"})

    async with Client(transport=httpx.MockTransport(handler)) as api:
        assert await api.start_sms("79000000000", captcha_token=captcha) == "challenge"


@pytest.mark.parametrize(
    "method,path",
    [("profile", "taxpayer"), ("taxes", "taxes"), ("invoice", "invoice/7")],
)
async def test_read_details(method, path):
    def handler(req):
        assert req.method == "GET"
        assert req.url.path == "/api/v1/" + path
        assert req.headers["authorization"] == "Bearer old"
        return httpx.Response(200, content=b'{"value":1.23}')

    async with client(handler) as api:
        args = (7,) if method == "invoice" else ()
        assert await getattr(api, method)(*args) == {"value": Decimal("1.23")}


def test_price_accepts_long_trailing_zeros_without_decimal_context():
    with localcontext() as context:
        context.prec = 2
        assert Item("Test item", Decimal("1." + "0" * 1000)).price == Decimal("1.00")


def test_price_rejects_long_fractional_tail_without_decimal_context():
    with localcontext() as context:
        context.prec = 2
        with pytest.raises(ValueError, match="multiple of 0.01"):
            Item("Test item", Decimal("1." + "0" * 1000 + "1"))


async def test_response_numbers_ignore_caller_traps():
    with localcontext() as ctx:
        ctx.traps[InvalidOperation] = False
        async with client(
            lambda req: httpx.Response(200, text='{"amount":1e99999999999999999999999}')
        ) as api:
            with pytest.raises(ProtocolError):
                await api.taxes()
        async with client(
            lambda req: httpx.Response(200, text='{"amount":1.25}')
        ) as api:
            assert (await api.taxes())["amount"] == Decimal("1.25")
        assert not ctx.flags[InvalidOperation]


@pytest.mark.parametrize(
    "body",
    [
        '{"token":"first","token":"second"}',
        r'{"token":"new","refreshToken":"\ud800"}',
    ],
)
async def test_invalid_rotation_clears_session(body):
    async with client(lambda req: httpx.Response(200, text=body)) as api:
        with pytest.raises(ProtocolError):
            await api.refresh()
        assert api.session is None


async def test_duplicate_receipt_id_never_replayed():
    calls = []

    def handler(req):
        calls.append(req.method)
        return httpx.Response(
            200, text='{"approvedReceiptUuid":"a","approvedReceiptUuid":"b"}'
        )

    async with client(handler) as api:
        with pytest.raises(ProtocolError):
            await api.create_receipt([Item("Чай", 1)])
    assert calls == ["POST"]
