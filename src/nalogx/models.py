import re
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


def required(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} не задано")
    return value.strip()


def inn(value: str, *, personal: bool = False) -> str:
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{12}" if personal else r"[0-9]{10}(?:[0-9]{2})?", value
    ):
        raise ValueError("Неверный формат ИНН")
    return value


def positive(number: int) -> int:
    if type(number) is not int or number <= 0:
        raise ValueError("Ожидается целое положительное число")
    return number


def rubles(cents: int) -> Decimal:
    return Decimal(f"{cents // 100}.{cents % 100:02d}")


@dataclass(frozen=True, slots=True, init=False)
class Item:
    """Цена за единицу в рублях. Доли копейки не округляются."""

    name: str
    price: Decimal
    quantity: int
    _cents: int = field(repr=False)

    def __init__(self, name: str, price: str | int | Decimal, quantity: int = 1):
        if isinstance(price, bool) or not isinstance(price, (str, int, Decimal)):
            raise TypeError("Передайте цену строкой, целым числом или Decimal")
        if isinstance(price, str) and not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", price):
            raise ValueError("Неверный формат цены")
        value = Decimal(price)
        if (
            not value.is_finite()
            or value <= 0
            or value.adjusted() > 17
            or value.adjusted() < -2
        ):
            raise ValueError("Цена вне допустимого диапазона")
        numerator, denominator = value.as_integer_ratio()
        cents, remainder = divmod(numerator * 100, denominator)
        if remainder:
            raise ValueError("Цена должна быть кратна копейке")
        name = required(name, "Название")
        # Match the web form, where string length counts UTF-16 code units.
        if len(name) > 256 or not 3 <= len(name.encode("utf-16-le")) // 2 <= 256:
            raise ValueError("Название должно содержать от 3 до 256 единиц UTF-16")
        object.__setattr__(self, "name", name)
        object.__setattr__(self, "price", rubles(cents))
        object.__setattr__(self, "quantity", positive(quantity))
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
        required(self.name, "Название")
        if type(self.foreign) is not bool or self.foreign != (self.tax_id is None):
            raise ValueError("Укажите либо российский ИНН, либо foreign=True")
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
            raise ValueError("Неверный формат токена")
        required(self.device_id, "Устройство")
        if self.refresh_token is not None:
            required(self.refresh_token, "Токен обновления")
