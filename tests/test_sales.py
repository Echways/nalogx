import json
from datetime import datetime

import httpx
import pytest

from nalogx import ApiError, Client, Item, Session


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
    assert failure.value.retry_after == delay
