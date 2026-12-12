
from app.router import route_post


def sample_post():
    return {
        "title": "UPI payment cashback partnership",
        "content": "Explore UPI payments and cashback offers for food delivery.",
        "topics": "upi payments,food delivery,cashback"
    }


def sample_agents():
    return [
        {
            "id": "swiggy-1",
            "company_name": "Swiggy",
            "industry": "Food delivery",
            "description": "Food ordering and delivery marketplace",
            "interests": "food delivery,restaurants",
            "keywords": "food,delivery",
            "active": 1
        },
        {
            "id": "phonepe-1",
            "company_name": "PhonePe",
            "industry": "Payments and fintech",
            "description": "UPI payments and merchant payment products",
            "interests": "upi payments,cashback,food delivery",
            "keywords": "upi,payments,cashback",
            "active": 1
        },
        {
            "id": "swiggy-2",
            "company_name": "Swiggy",
            "industry": "Food delivery",
            "description": "Food ordering and delivery marketplace",
            "interests": "food delivery,restaurants",
            "keywords": "food,delivery",
            "active": 1
        },
        {
            "id": "bajaj-1",
            "company_name": "Bajaj Auto",
            "industry": "Automotive manufacturing",
            "description": "Motorcycles and mobility products",
            "interests": "automotive,motorcycles",
            "keywords": "vehicle,motorcycle",
            "active": 1
        }
    ]


def test_same_company_agents_are_excluded():
    agents = sample_agents()

    matches = route_post(
        sample_post(), agents, {}, "swiggy-1"
    )

    matched_ids = [m["agent_id"] for m in matches]

    assert "swiggy-1" not in matched_ids
    assert "swiggy-2" not in matched_ids


def test_relevant_payment_agent_is_matched():
    matches = route_post(
        sample_post(), sample_agents(), {}, "swiggy-1"
    )

    matched_ids = [m["agent_id"] for m in matches]

    assert "phonepe-1" in matched_ids


def test_unrelated_agent_is_not_matched():
    matches = route_post(
        sample_post(), sample_agents(), {}, "swiggy-1"
    )

    matched_ids = [m["agent_id"] for m in matches]

    assert "bajaj-1" not in matched_ids


def test_inactive_agents_are_excluded():
    agents = sample_agents()
    agents[1]["active"] = 0

    matches = route_post(
        sample_post(), agents, {}, "swiggy-1"
    )

    matched_ids = [m["agent_id"] for m in matches]

    assert "phonepe-1" not in matched_ids


def test_subscription_bonus_is_applied():
    agents = sample_agents()

    without_subscription = route_post(
        sample_post(), agents, {}, "swiggy-1"
    )

    subscriptions = {
        "phonepe-1": [
            {
                "topic": "upi payments",
                "min_score": 0.25,
                "enabled": 1
            }
        ]
    }

    with_subscription = route_post(
        sample_post(), agents, subscriptions, "swiggy-1"
    )

    before = next(
        m for m in without_subscription
        if m["agent_id"] == "phonepe-1"
    )

    after = next(
        m for m in with_subscription
        if m["agent_id"] == "phonepe-1"
    )

    assert after["final_score"] > before["final_score"]
    assert "subscription bonus=0.25" in after["reason"]
