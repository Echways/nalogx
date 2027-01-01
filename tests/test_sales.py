import json
from datetime import datetime

import httpx
import pytest

from nalogx import ApiError, Buyer, Client, Item, Session


def test_item_rejects_lone_surrogate_with_localized_error():
    with pytest.raises(ValueError, match="name contains invalid Unicode"):
        Item("ab\ud800", "1.00")


async def test_actionable_validation_errors():
    with pytest.raises(ValueError, match="799[.]90"):
        Item("Чай", "799,90")
    with pytest.raises(ValueError, match="quantity"):
        Item("Чай", 1, False)
    async with Client() as api:
        with pytest.raises(TypeError, match=r"items\[1\] must be an Item"):
            await api.create_receipt([Item("Чай", 1), None])
        with pytest.raises(ValueError, match="limit"):
            await api.incomes(limit=0)
        for operation in (api.invoice, api.cancel_invoice, api.approve_invoice):
            with pytest.raises(ValueError, match="invoice_id"):
                await operation(0)


@pytest.mark.parametrize("name", ["  аб ", "я" * 257, "а" * 255 + "😀"])
def test_invalid_item_name(name):
    with pytest.raises(ValueError, match="256"):
        Item(name, 1)


@pytest.mark.parametrize("name", ["Чай", "я" * 256, "а" * 254 + "😀"])
def test_trimmed_item_name(name):
    assert Item(f" {name} ", 1).name == name


@pytest.mark.parametrize("delay", [None, "120", "Wed, 21 Oct 2026 07:28:00 GMT"])
async def test_maintenance_preserves_sale_time_without_replay(delay):
    calls = []

    def handler(request):
        calls.append(json.loads(request.content))
        return httpx.Response(503, headers={"Retry-After": delay} if delay else {})

    async with Client(
        Session("token", "device"), transport=httpx.MockTransport(handler)
    ) as api:
        when = "2026-01-01T00:30:00+03:00"
        with pytest.raises(ApiError) as failure:
            await api.create_receipt(
                [Item("Чай", 100)], sold_at=datetime.fromisoformat(when)
            )
    assert len(calls) == 1
    assert calls[0]["operationTime"] == when
    assert datetime.fromisoformat(calls[0]["requestTime"]).utcoffset() is not None
    assert failure.value.status == 503
    assert str(failure.value) == "My Tax returned HTTP 503"
    assert failure.value.retry_after == delay


@pytest.mark.parametrize(
    ("buyer", "expected"),
    [
        (None, "FROM_INDIVIDUAL"),
        (Buyer("ООО Пример", "1234567890"), "FROM_LEGAL_ENTITY"),
        (Buyer(" Example ", foreign=True), "FROM_FOREIGN_AGENCY"),
    ],
)
async def test_buyer_fields_on_both_documents(buyer, expected):
    if buyer and buyer.foreign:
        assert buyer.name == "Example"

    def handler(request):
        payload = json.loads(request.content)
        name = buyer.name if buyer else None
        tax_id = buyer.tax_id if buyer else None
        if request.url.path.endswith("/income"):
            assert payload["client"] == {
                "incomeType": expected,
                "displayName": name,
                "inn": tax_id,
            }
            return httpx.Response(200, json={"approvedReceiptUuid": "id"})
        assert payload["clientType"] == expected
        assert payload.get("clientName") == name
        assert payload.get("clientInn") == tax_id
        assert ("clientInn" in payload) == (tax_id is not None)
        assert ("clientName" in payload) == (buyer is not None)
        return httpx.Response(200, json={"id": 1})

    async with Client(
        Session("token", "device"), transport=httpx.MockTransport(handler)
    ) as api:
        items = [Item("Чай", 100)]
        await api.create_receipt(items, buyer=buyer)
        await api.create_invoice(items, buyer=buyer, phone="79000000000", bank="Bank")
