import pytest

from app.ai.rules import resolve
from app.ai.schemas import Issue


def step(**kw):
    s = resolve(Issue(order_number=kw.pop("order_number", "123-456"), **kw))
    return s.name if s else None


def test_no_problem_has_no_step():
    assert step() is None


@pytest.mark.parametrize(
    ("kw", "expected"),
    [
        (dict(product="paddle-board", problem="missing-accessory"), "ship-part"),
        (dict(product="paddle-board", problem="slow-leak"), "valve-check"),
        (dict(product="paddle-board", problem="slow-leak", valve_checked=True), "ask-details"),
        (
            dict(product="paddle-board", problem="slow-leak", valve_checked=True,
                 days_since_delivery=30),
            "new-board",
        ),
        (
            dict(product="paddle-board", problem="slow-leak", valve_checked=True,
                 days_since_delivery=31),
            "patch-kit",
        ),
        (dict(product="paddle-board", problem="seam-split"), "escalate"),
        (dict(product="shelving", problem="missing-hardware"), "hardware-kit"),
        (dict(product="shelving", problem="wrong-finish"), "exchange"),
        (dict(product="shelving", problem="damaged-frame"), "full-replacement"),
        (dict(product="shelving", problem="damaged-panels"), "ask-details"),
        (dict(product="shelving", problem="damaged-panels", part_numbers=["S-01", "S-02"]),
         "ship-panels"),
        (dict(product="shelving", problem="damaged-panels",
              part_numbers=["S-01", "S-02", "S-03"]), "full-replacement"),
    ],
)
def test_rules(kw, expected):
    assert step(**kw) == expected


def test_team_step_without_order_number_asks_for_details():
    assert step(product="shelving", problem="missing-hardware", order_number=None) == "ask-details"


def test_customer_facing_step_does_not_need_order_number():
    assert step(product="paddle-board", problem="slow-leak", order_number=None) == "valve-check"


def test_escalate_without_order_number_still_escalates():
    assert step(product="paddle-board", problem="seam-split", order_number=None) == "escalate"
