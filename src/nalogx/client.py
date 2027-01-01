import asyncio
import json
import re
from collections.abc import AsyncIterator, Sequence
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
from hashlib import sha256
from types import TracebackType
from typing import Any, Literal
from uuid import uuid4

import httpx

from ._sales import buyer_type, services_payload
from .models import Buyer, Item, Reason, Session, inn, positive, required

API = "https://lknpd.nalog.ru/api"
Data = dict[str, Any]


class Error(Exception):
    """Базовая ошибка клиента."""


class ApiError(Error):
    def __init__(self, status: int, *, retry_after: str | None = None):
        self.retry_after = retry_after
        self.status = status
        super().__init__(f"My Tax returned HTTP {status}")


class AuthError(Error):
    """Требуется авторизация."""


class ProtocolError(Error):
    """Ответ сервера имеет неожиданный формат."""


class NetworkError(Error):
    """Не удалось получить ответ. Запись могла состояться."""


def _invalid_constant(value: str) -> None:
    raise ProtocolError("Invalid JSON number")


def _unique_fields(pairs: list[tuple[str, Any]]) -> Data:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ProtocolError("Duplicate JSON field")
    return result


def _receipt_id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", value):
        raise ValueError(
            "receipt_id must contain only ASCII letters, digits, underscores or hyphens"
        )
    return value


def print_url(tax_id: str, receipt_id: str) -> str:
    return f"{API}/receipt/{inn(tax_id, personal=True)}/{_receipt_id(receipt_id)}/print"


def _time(value: datetime) -> str:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Use a timezone-aware datetime")
    return value.isoformat()


def _phone(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"7[0-9]{10}", value):
        raise ValueError("Use phone format 7XXXXXXXXXX")
    return value


def _text(data: Data, key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ProtocolError(f"Missing or invalid response field {key}")
    return value


class Client:
    """Один клиент на один аккаунт и цикл событий asyncio."""

    def __init__(
        self,
        session: Session | None = None,
        *,
        timeout: float = 15,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self._session = session
        self._signed_in = session is not None
        self._device = session.device_id if session else uuid4().hex
        self._lock = asyncio.Lock()
        self._http = httpx.AsyncClient(
            base_url=API + "/",
            timeout=timeout,
            transport=transport,
            trust_env=False,
            headers={"User-Agent": "nalogx"},
        )

    @property
    def session(self) -> Session | None:
        return self._session

    async def __aenter__(self) -> "Client":
        await self._http.__aenter__()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _send(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        body: Data | None = None,
        params: Data | None = None,
    ) -> Data:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        try:
            response = await self._http.request(
                method, path, headers=headers, json=body, params=params
            )
        except httpx.RequestError:
            raise NetworkError(
                "Connection failed. Check the account before retrying a write."
            ) from None
        if not response.is_success:
            raise ApiError(
                response.status_code, retry_after=response.headers.get("Retry-After")
            )
        try:
            with localcontext() as context:
                context.traps[InvalidOperation] = True
                result = response.json(
                    parse_float=Decimal,
                    parse_constant=_invalid_constant,
                    object_pairs_hook=_unique_fields,
                )
        except (ValueError, InvalidOperation, RecursionError):
            raise ProtocolError("Expected valid JSON") from None
        if path == "v1/payment-type/table":
            if not isinstance(result, list) or not all(
                isinstance(row, dict) for row in result
            ):
                raise ProtocolError("Expected a list of payment details")
            return {"items": result}
        if not isinstance(result, dict):
            raise ProtocolError("Expected a JSON object")
        return result

    async def _authenticate(self, path: str, body: Data) -> Session:
        body["deviceInfo"] = {
            "sourceType": "WEB",
            "sourceDeviceId": self._device,
            "appVersion": "1.0.0",
            "metaDetails": {"userAgent": "nalogx"},
        }
        data = await self._send("POST", "v1/auth/" + path, body=body)
        refresh = data.get("refreshToken", body.get("refreshToken"))
        try:
            self._session = Session(_text(data, "token"), self._device, refresh)
        except ValueError:
            raise ProtocolError("Invalid session in response") from None
        return self._session

    async def _login(self, path: str, body: Data) -> Session:
        async with self._lock:
            if self._signed_in:
                raise AuthError("Create a new client to sign in again")
            result = await self._authenticate(path, body)
            self._signed_in = True
            return result

    async def login(self, tax_id: str, password: str) -> Session:
        required(password, "password")
        return await self._login(
            "lkfl", {"username": inn(tax_id, personal=True), "password": password}
        )

    async def start_sms(self, phone: str, *, captcha_token: str | None = None) -> str:
        async with self._lock:
            if self._signed_in:
                raise AuthError("Create a new client to sign in again")
            body: Data = {
                "phone": _phone(phone),
                "requireTpToBeActive": True,
                "deviceData": {"sourceType": "WEB"},
            }
            if captcha_token is not None:
                body["captchaToken"] = required(captcha_token, "captcha_token")
            data = await self._send(
                "POST",
                "v2/auth/challenge/sms/start",
                body=body,
            )
            return _text(data, "challengeToken")

    async def verify_sms(self, phone: str, challenge: str, code: str) -> Session:
        return await self._login(
            "challenge/sms/verify",
            {
                "phone": _phone(phone),
                "challengeToken": required(challenge, "challenge"),
                "code": required(code, "code"),
            },
        )

    def _active(self) -> Session:
        if not self._session:
            raise AuthError("Sign in first")
        return self._session

    async def _refresh(self, old: Session) -> Session:
        async with self._lock:
            if old is not self._session:
                return self._active()
            if not old.refresh_token:
                raise AuthError("No refresh token available")
            try:
                return await self._authenticate(
                    "token", {"refreshToken": old.refresh_token}
                )
            except (Exception, asyncio.CancelledError):
                self._session = None
                raise

    async def refresh(self) -> Session:
        return await self._refresh(self._active())

    async def _authorized(
        self,
        method: str,
        path: str,
        *,
        params: Data | None = None,
        body: Data | None = None,
    ) -> Data:
        async with self._lock:
            session = self._active()
        can_retry = method == "GET"
        while True:
            try:
                return await self._send(
                    method, "v1/" + path, token=session.token, params=params, body=body
                )
            except ApiError as error:
                if error.status != 401:
                    raise
                if not session.refresh_token:
                    if session is self._session:
                        self._session = None
                    raise
                if not can_retry:
                    raise
            session = await self._refresh(session)
            can_retry = False

    async def _get(self, path: str, params: Data | None = None) -> Data:
        return await self._authorized("GET", path, params=params)

    async def _post(self, path: str, body: Data | None = None) -> Data:
        return await self._authorized("POST", path, body=body)

    async def profile(self) -> Data:
        return await self._get("taxpayer")

    async def taxes(self) -> Data:
        return await self._get("taxes")

    async def payment_types(self) -> list[Data]:
        rows: list[Data] = (await self._get("payment-type/table"))["items"]
        return rows

    async def receipt(self, tax_id: str, receipt_id: str) -> Data:
        return await self._get(
            f"receipt/{inn(tax_id, personal=True)}/{_receipt_id(receipt_id)}/json"
        )

    async def incomes(
        self,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Data:
        if type(offset) is not int or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        params: Data = {
            "offset": offset,
            "limit": positive(limit, "limit"),
            "sortBy": "operation_time:desc",
        }
        if start is not None:
            params["from"] = _time(start)
        if end is not None:
            params["to"] = _time(end)
        if (
            start
            and end
            and start.astimezone(timezone.utc) > end.astimezone(timezone.utc)
        ):
            raise ValueError("start must not be later than end")
        return await self._get("incomes", params)

    async def iter_incomes(
        self,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 50,
    ) -> AsyncIterator[Data]:
        offset = 0
        seen: set[bytes] = set()
        while True:
            page = await self.incomes(start=start, end=end, offset=offset, limit=limit)
            rows, more = page.get("content"), page.get("hasMore")
            if (
                not isinstance(rows, list)
                or not isinstance(more, bool)
                or (more and not rows)
                or not all(isinstance(row, dict) for row in rows)
            ):
                raise ProtocolError("Invalid income page")
            current_offset = page.get("currentOffset", offset)
            if type(current_offset) is not int or current_offset != offset:
                raise ProtocolError("Unexpected income page offset")
            if more or seen:
                fingerprint = sha256(
                    json.dumps(rows, sort_keys=True, default=repr).encode()
                ).digest()
                if fingerprint in seen:
                    raise ProtocolError("Repeated income page")
                if more:
                    seen.add(fingerprint)
            for row in rows:
                yield row
            if not more:
                return
            offset += len(rows)

    async def create_receipt(
        self,
        items: Sequence[Item],
        *,
        buyer: Buyer | None = None,
        payment: Literal["CASH", "WIRE"] = "CASH",
        sold_at: datetime | None = None,
    ) -> str:
        """Регистрирует доход и возвращает идентификатор чека."""
        if payment not in ("CASH", "WIRE"):
            raise ValueError("payment must be CASH or WIRE")
        now = datetime.now().astimezone()
        customer: Data = {
            "incomeType": buyer_type(buyer),
            "displayName": buyer.name if buyer else None,
            "inn": buyer.tax_id if buyer else None,
        }
        data = await self._post(
            "income",
            {
                **services_payload(items),
                "client": customer,
                "paymentType": payment,
                "operationTime": _time(now if sold_at is None else sold_at),
                "requestTime": _time(now),
                "ignoreMaxTotalIncomeRestriction": False,
            },
        )
        receipt_id = _text(data, "approvedReceiptUuid")
        try:
            return _receipt_id(receipt_id)
        except ValueError:
            raise ProtocolError("Invalid receipt ID in response") from None

    async def cancel_receipt(self, receipt_id: str, reason: Reason) -> Data:
        now = _time(datetime.now().astimezone())
        return await self._post(
            "cancel",
            {
                "receiptUuid": _receipt_id(receipt_id),
                "comment": Reason(reason).value,
                "requestTime": now,
                "operationTime": now,
            },
        )

    async def create_invoice(
        self,
        items: Sequence[Item],
        *,
        phone: str,
        bank: str,
        buyer: Buyer | None = None,
    ) -> Data:
        """Выставляет счёт с оплатой по номеру телефона."""
        body = services_payload(items, invoice=True)
        body.update(
            paymentType="PHONE",
            type="MANUAL",
            phone=_phone(phone),
            bankName=required(bank, "bank"),
            clientType=buyer_type(buyer),
        )
        if buyer is not None:
            body["clientName"] = buyer.name
            if buyer.tax_id:
                body["clientInn"] = buyer.tax_id
        result = await self._post("invoice", body)
        invoice_id = result.get("invoiceId", result.get("id"))
        legacy_id = result.get("id", invoice_id)
        if (
            type(invoice_id) is not int
            or invoice_id <= 0
            or type(legacy_id) is not int
            or legacy_id != invoice_id
        ):
            raise ProtocolError(
                "Missing, invalid or conflicting invoice ID in response"
            )
        result["id"] = invoice_id
        return result

    async def invoice(self, invoice_id: int) -> Data:
        return await self._get(f"invoice/{positive(invoice_id, 'invoice_id')}")

    async def cancel_invoice(self, invoice_id: int) -> Data:
        return await self._post(f"invoice/{positive(invoice_id, 'invoice_id')}/cancel")

    async def approve_invoice(self, invoice_id: int) -> Data:
        return await self._post(f"invoice/{positive(invoice_id, 'invoice_id')}/approve")
