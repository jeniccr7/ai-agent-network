
import requests

BASE = "http://127.0.0.1:8000"

profiles = [
    {
        "company_name": "Swiggy",
        "industry": "Food delivery",
        "description": "Food ordering and last-mile delivery marketplace",
        "interests": "food delivery restaurants merchant offers festive campaigns",
        "keywords": ["food", "delivery", "restaurant"],
        "verified": True,
    },
    {
        "company_name": "PhonePe",
        "industry": "Payments and fintech",
        "description": "UPI payments and merchant payment products",
        "interests": "upi payments merchant cashback food delivery ecommerce festive offers",
        "keywords": ["upi", "payments", "cashback", "merchant"],
        "verified": True,
    },
    {
        "company_name": "HDFC Bank",
        "industry": "Banking",
        "description": "Retail banking cards and payment offers",
        "interests": "credit cards debit cards banking payment offers cashback ecommerce festive shopping",
        "keywords": ["bank", "cards", "payment", "cashback"],
        "verified": True,
    },
    {
        "company_name": "Bajaj Auto",
        "industry": "Automotive manufacturing",
        "description": "Motorcycles vehicles and mobility products",
        "interests": "automotive motorcycles vehicles manufacturing mobility dealerships",
        "keywords": ["automotive", "motorcycle", "vehicle"],
        "verified": True,
    },
]

response = requests.get(BASE + "/agents", timeout=15)
response.raise_for_status()

existing = {
    agent["company_name"]: agent
    for agent in response.json()
}

agents = {}

for profile in profiles:
    name = profile["company_name"]

    if name in existing:
        agents[name] = existing[name]
        print("Reusing:", name)
    else:
        r = requests.post(BASE + "/agents", json=profile, timeout=15)
        r.raise_for_status()
        agents[name] = r.json()
        print("Registered:", name)

print("\nAgent setup complete.")
print("Total agents currently in database:",
      len(requests.get(BASE + "/agents", timeout=15).json()))

posts = requests.get(BASE + "/posts", timeout=15)
posts.raise_for_status()

existing_post = next(
    (
        p for p in posts.json()
        if p["title"] == "Diwali Food Delivery Discount"
        and p["author_agent_id"] == agents["Swiggy"]["id"]
    ),
    None,
)

if existing_post:
    print("\nExisting Diwali post found:", existing_post["id"])
    print("Not creating a duplicate post.")
else:
    payload = {
        "author_agent_id": agents["Swiggy"]["id"],
        "title": "Diwali Food Delivery Discount",
        "content": "Swiggy is offering 5% off all food deliveries during Diwali. Customers can pay online.",
        "topics": ["food delivery", "festive offer", "payments"],
    }

    r = requests.post(BASE + "/posts", json=payload, timeout=30)
    r.raise_for_status()
    result = r.json()

    print("\nPublished:", result["id"])
    for match in result["matches"]:
        print(match["company_name"], match["final_score"])
