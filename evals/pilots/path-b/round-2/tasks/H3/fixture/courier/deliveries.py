"""Deliveries and their states."""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

STATES = ("assigned", "picked_up", "delivered", "failed")


class DeliveryError(Exception):
    pass


@dataclass
class Delivery:
    id: str
    driver_id: str
    shop_id: str
    state: str = "assigned"
    signed_by: Optional[str] = None
    delivered_at: Optional[datetime] = None
    failure_reason: Optional[str] = None


def pick_up(delivery, driver_id):
    _check_driver(delivery, driver_id)
    if delivery.state != "assigned":
        raise DeliveryError("only an assigned delivery can be picked up")
    delivery.state = "picked_up"


def mark_delivered(delivery, driver_id, signed_by, at):
    """Mark a picked-up delivery delivered, with who signed and when (UTC)."""
    _check_driver(delivery, driver_id)
    if delivery.state != "picked_up":
        raise DeliveryError("only a picked-up delivery can be delivered")
    if not signed_by.strip():
        raise DeliveryError("the name of the person who signed is required")
    delivery.state = "delivered"
    delivery.signed_by = signed_by.strip()
    delivery.delivered_at = at


def mark_failed(delivery, driver_id, reason):
    _check_driver(delivery, driver_id)
    if delivery.state != "picked_up":
        raise DeliveryError("only a picked-up delivery can fail")
    delivery.state = "failed"
    delivery.failure_reason = reason


def _check_driver(delivery, driver_id):
    if delivery.driver_id != driver_id:
        raise DeliveryError("this delivery is assigned to another driver")
