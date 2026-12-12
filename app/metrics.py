"""Prometheus egyedi metrikák az üzleti eseményekhez."""

from prometheus_client import Counter

BOOKINGS_CREATED = Counter(
    "lovaspont_bookings_created_total",
    "Sikeresen létrehozott foglalások száma.",
)
BOOKINGS_REJECTED = Counter(
    "lovaspont_bookings_rejected_total",
    "Elutasított foglalási kísérletek száma ok szerint.",
    ["reason"],
)
AVAILABILITY_REQUESTS = Counter(
    "lovaspont_availability_requests_total",
    "Szabad lovak lekérdezések száma.",
)
