import httpx
import pytest

from nalogx import Client, ProtocolError, Session


async def test_short_pages_and_mutation():
    offsets = []

    def handler(request):
        offset = int(request.url.params["offset"])
        offsets.append(offset)
        assert offset in (0, 2, 4)
        rows = [{"id": number} for number in ([3, 4] if offset == 2 else [1, 2])]
        return httpx.Response(
            200, json={"content": rows, "hasMore": offset < 4, "currentOffset": offset}
        )

    async with Client(
        Session("token", "device"), transport=httpx.MockTransport(handler)
    ) as api:
        rows = api.iter_incomes(limit=50)
        first = await anext(rows)
        first.clear()
        assert [(await anext(rows))["id"] for _ in range(3)] == [2, 3, 4]
        with pytest.raises(ProtocolError):
            await anext(rows)
    assert offsets == [0, 2, 4]


async def test_single_page_skips_fingerprint(monkeypatch):
    def handler(request):
        return httpx.Response(200, json={"content": [{"id": 1}], "hasMore": False})

    monkeypatch.setattr(
        "nalogx.client.sha256", lambda _: pytest.fail("unnecessary hash")
    )
    async with Client(
        Session("token", "device"), transport=httpx.MockTransport(handler)
    ) as api:
        assert [row async for row in api.iter_incomes()] == [{"id": 1}]
