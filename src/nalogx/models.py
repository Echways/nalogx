import re
from dataclasses import dataclass, field
from decimal import Context, Decimal, Inexact, InvalidOperation
from enum import Enum


def required(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError(f"{label} contains invalid Unicode") from None
    return value.strip()


def inn(value: str, *, personal: bool = False) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{12}" if personal else r"[0-9]{10}(?:[0-9]{2})?", value
    ):
        raise ValueError(
            f"tax_id must contain {12 if personal else '10 or 12'} ASCII digits"
        )
    return value


def positive(number: int, field_name: str) -> int:
    if type(number) is not int or number <= 0:
        raise ValueError(f"{field_name} must be a positive integer")
    return number


def rubles(cents: int) -> Decimal:
    return Decimal(f"{cents // 100}.{cents % 100:02d}")


@dataclass(frozen=True, slots=True, init=False)
class Item:
    """Позиция чека или счёта. Цена в рублях с точностью до копейки."""

    name: str
    price: Decimal
    quantity: int
    _cents: int = field(repr=False)

    def __init__(self, name: str, price: str | int | Decimal, quantity: int = 1):
        if isinstance(price, bool) or not isinstance(price, (str, int, Decimal)):
            raise TypeError("Pass price as a string, int or Decimal")
        if isinstance(price, str) and not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", price):
            raise ValueError('Use a decimal point for price, for example "799.90"')
        value = Decimal(price)
        if (
            not value.is_finite()
            or value <= 0
            or value.adjusted() > 17
            or value.adjusted() < -2
        ):
            raise ValueError("Minimum price is 0.01 RUB with up to 18 integer digits")
        # Bound the coefficient before converting to an integer, even for long tails.
        context = Context(prec=20, traps=[Inexact, InvalidOperation])
        try:
            price = context.quantize(value, Decimal("0.01"))
        except (Inexact, InvalidOperation):
            raise ValueError("price must be a multiple of 0.01 RUB") from None
        cents = int(context.scaleb(price, Decimal(2)))
        name = required(name, "name")
        invalid_length = (
            len(name) > 256 or not 3 <= len(name.encode("utf-16-le")) // 2 <= 256
        )
        if invalid_length:
            raise ValueError("name must contain 3 to 256 UTF-16 code units")
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "price", price)
        object.__setattr__(self, "quantity", positive(quantity, "quantity"))
        object.__setattr__(self, "_cents", cents)

    @property
    def total(self) -> Decimal:
        return rubles(self._cents * self.quantity)


@dataclass(frozen=True, slots=True)
class Buyer:
    """Организация или ИП. Для иностранной организации укажите foreign=True."""

    name: str
    tax_id: str | None = None
    foreign: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", required(self.name, "name"))
        if type(self.foreign) is not bool or self.foreign != (self.tax_id is None):
            raise ValueError("Specify either a Russian tax_id or foreign=True")
        if self.tax_id is not None:
            inn(self.tax_id)


class Reason(str, Enum):
    ERROR = "Чек сформирован ошибочно"
    REFUND = "Чек возвращен"


@dataclass(frozen=True, slots=True)
class Session:
    token: str = field(repr=False)
    device_id: str = field(repr=False)
    refresh_token: str | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if not isinstance(self.token, str) or not re.fullmatch(r"[!-~]+", self.token):
            raise ValueError("token must contain only visible ASCII characters")
        required(self.device_id, "device_id")
        if self.refresh_token is not None:
            required(self.refresh_token, "refresh_token")
