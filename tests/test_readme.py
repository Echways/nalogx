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
