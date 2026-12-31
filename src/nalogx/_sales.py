"""Shared receipt and invoice payloads."""

from collections.abc import Sequence
from typing import Any

from .models import Buyer, Item, rubles


def buyer_type(buyer: Buyer | None) -> str:
    if buyer is None:
        return "FROM_INDIVIDUAL"
    return "FROM_FOREIGN_AGENCY" if buyer.foreign else "FROM_LEGAL_ENTITY"


def services_payload(items: Sequence[Item], *, invoice: bool = False) -> dict[str, Any]:
    services: list[dict[str, Any]] = []
    total_cents = 0
    for index, item in enumerate(items):
        if not isinstance(item, Item):
            raise TypeError("Ожидаются позиции Item")
        service: dict[str, Any] = {
            "name": item.name,
            "amount": str(item.price),
            "quantity": item.quantity,
        }
        if invoice:
            service["serviceNumber"] = index
        services.append(service)
        total_cents += item._cents * item.quantity
    if not services:
        raise ValueError("Добавьте хотя бы одну позицию")
    return {"services": services, "totalAmount": str(rubles(total_cents))}
