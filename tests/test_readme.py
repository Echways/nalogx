import re
from pathlib import Path

import httpx
import pytest


@pytest.mark.parametrize("filename", ["README.md", "README.en.md"])
def test_examples(monkeypatch, capsys, filename):
    blocks = re.findall(r"```python\n(.*?)```", Path(filename).read_text(), re.S)
    calc, main, sms, receipt = blocks
    exec(calc, {})
    for key, value in {
        "NALOG_INN": "123456789012",
        "NALOG_PASSWORD": "dummy",
        "BUYER_INN": "1234567890",
        "NALOG_PHONE": "79000000000",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr("builtins.input", lambda _: "0123")

    async def send(self, request, **kwargs):
        data = {
            "lkfl": {"token": "access"},
            "incomes": {"content": [], "hasMore": False},
            "start": {"challengeToken": "challenge"},
            "verify": {"token": "access"},
            "income": {"approvedReceiptUuid": "id"},
        }[request.url.path.split("/")[-1]]
        return httpx.Response(200, json=data)

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    exec(main, {"__name__": "__main__"})
    assert capsys.readouterr().out == "0\n"
    exec(
        "import asyncio, os\nfrom nalogx import Client\nasync def demo():\n    async with Client() as api:\n"
        + "\n".join("        " + line for line in (sms + receipt).splitlines())
        + "\n        return link\nresult = asyncio.run(demo())",
        scope := {},
    )
    assert scope["result"].endswith("/id/print")


def test_russian_reference(monkeypatch):
    source = Path("docs/ru/api.md").read_text()
    main, sms, page, count, items, receipt, invoice, errors = re.findall(
        r"```python\n(.*?)```", source, re.S
    )
    for key, value in {
        "NALOG_INN": "123456789012",
        "NALOG_PASSWORD": "dummy",
        "BUYER_INN": "1234567890",
        "NALOG_PHONE": "79000000000",
        "NALOG_BANK": "Bank",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr("builtins.input", lambda _: "0123")
    calls = []

    async def send(self, request, **kwargs):
        path = request.url.path.split("/")[-1]
        calls.append(path)
        if path == "incomes":
            first = request.url.params["offset"] == "0"
            return httpx.Response(
                200, json={"content": [{"id": int(first)}], "hasMore": first}
            )
        return httpx.Response(
            200,
            json={
                "lkfl": {"token": "access"},
                "start": {"challengeToken": "challenge"},
                "verify": {"token": "access"},
                "taxpayer": {},
                "income": {"approvedReceiptUuid": "id"},
                "json": {},
                "invoice": {"invoiceId": 42},
                "42": {},
            }[path],
        )

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    exec(main, {"__name__": "__main__"})
    assert calls == ["lkfl", "taxpayer"]
    body = "\n".join(
        [
            sms,
            page,
            count,
            items,
            receipt,
            invoice,
            errors,
            "return count, invoice_id, link",
        ]
    )
    exec(
        "import asyncio, os\nfrom nalogx import Client\nasync def demo():\n    async with Client() as api:\n        seller = os.environ['NALOG_INN']\n"
        + "\n".join("        " + line for line in body.splitlines())
        + "\nresult = asyncio.run(demo())",
        scope := {},
    )
    assert scope["result"][:2] == (2, 42)
    assert scope["result"][2].endswith("/id/print")
    assert calls.count("income") == calls.count("invoice") == 1
