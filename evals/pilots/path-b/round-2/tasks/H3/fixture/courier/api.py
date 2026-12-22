"""Request handlers the drivers' app calls. Each takes a decoded request and returns a response dict."""
from datetime import datetime

from courier.deliveries import DeliveryError, mark_delivered


def handle_mark_delivered(request, deliveries):
    """Body: {"delivery_id", "signed_by", "at" (ISO 8601, UTC)}; the web layer adds "driver_id"."""
    delivery = deliveries.get(request.get("delivery_id"))
    if delivery is None:
        return {"status": 404, "error": "unknown delivery"}
    try:
        at = datetime.fromisoformat(request["at"])
        mark_delivered(delivery, request["driver_id"], request.get("signed_by", ""), at)
    except (KeyError, ValueError) as exc:
        return {"status": 400, "error": "bad request: {}".format(exc)}
    except DeliveryError as exc:
        return {"status": 409, "error": str(exc)}
    return {"status": 200, "state": delivery.state}
