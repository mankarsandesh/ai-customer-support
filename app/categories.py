"""Company categories. Each one suggests starting topics and a tone for onboarding."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    label: str
    tone: str
    topics: dict[str, str]


CATEGORIES: dict[str, Category] = {
    "online-store": Category(
        "Online store",
        'Friendly and short. Sign off with "Best wishes, the team".',
        {
            "shipping": "delivery times, tracking, shipping costs",
            "returns": "how to return, refund windows, exchanges",
            "products": "materials, sizes, care, availability",
            "payments": "payment methods, failed payments, invoices",
            "orders": "changing or cancelling an order, order status",
        },
    ),
    "software": Category(
        "Software",
        'Clear and helpful, with steps when needed. Sign off with "Thanks, the team".',
        {
            "billing": "plans, invoices, upgrades and downgrades",
            "account": "logging in, passwords, team members",
            "bugs": "something not working as expected",
            "features": "how to use a feature, feature requests",
            "integrations": "connecting to other tools and APIs",
        },
    ),
    "services": Category(
        "Services",
        'Warm and professional. Sign off with "Kind regards, the team".',
        {
            "bookings": "making or changing an appointment",
            "pricing": "prices, quotes, what is included",
            "availability": "opening hours, lead times, areas served",
            "cancellations": "cancelling or rescheduling, cancellation fees",
        },
    ),
    "hospitality": Category(
        "Hospitality",
        'Welcoming and warm. Sign off with "We look forward to seeing you, the team".',
        {
            "reservations": "booking, changing or confirming a stay or table",
            "amenities": "rooms, facilities, dietary needs, accessibility",
            "location": "address, parking, directions, check-in times",
            "cancellations": "cancelling a booking, deposits and refunds",
        },
    ),
    "other": Category(
        "Other",
        'Friendly and clear. Sign off with "Best wishes, the team".',
        {
            "general": "general questions about the company",
            "billing": "payments, invoices, refunds",
            "account": "account access and changes",
        },
    ),
}


def suggestions(category: str) -> dict:
    cat = CATEGORIES.get(category, CATEGORIES["other"])
    return {"tone": cat.tone, "topics": dict(cat.topics)}
