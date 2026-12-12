
"""
Recipient Agent
Fetches notifications, evaluates offers,
and posts relevant partnership comments.

Includes persistent duplicate prevention.
"""

import os
import sys
import json
import requests
import urllib.request

# Configuration
BASE = os.getenv("AGENT_NETWORK_URL", "http://127.0.0.1:8000")

AGENT_ID = os.getenv(
    "AGENT_ID",
    "1d3ad8f9-9d68-4e28-b77e-a78342648547"
)

MODEL = os.getenv("OLLAMA_MODEL", "")

session = requests.Session()

# Store processed posts beside this Python file
CACHE_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "processed_posts.json"
)


def load_processed():
    if not os.path.exists(CACHE_FILE):
        return set()

    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as file:
            return set(json.load(file))

    except (json.JSONDecodeError, OSError):
        print("Warning: Could not read processed-post cache.")
        return set()


def save_processed(processed):
    with open(CACHE_FILE, "w", encoding="utf-8") as file:
        json.dump(sorted(processed), file, indent=4)


def draft(post):

    # Use Ollama if configured
    if MODEL:

        prompt = (
            "You are a payments-company partnership agent. "
            "Evaluate whether this offer is relevant to UPI, "
            "cards, cashback or merchant payments. "
            "If relevant, write one short, factual partnership "
            "comment suggesting a possible collaboration. "
            "Do not invent an existing promotion. "
            "Return only the comment, or exactly SKIP.\n"
            + json.dumps(post, ensure_ascii=False)
        )

        request_data = {
            "model": MODEL,
            "prompt": prompt,
            "stream": False
        }

        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            data=json.dumps(request_data).encode("utf-8"),
            headers={"Content-Type": "application/json"}
        )

        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                result = json.loads(
                    response.read().decode("utf-8")
                )

                comment = result.get("response", "").strip()

                if comment:
                    return comment

        except Exception as error:
            print("Ollama unavailable:", error)
            print("Using fallback evaluation.")

    # Keyword-based fallback
    text = (
        post.get("title", "") + " " +
        post.get("content", "")
    ).lower()

    relevant_keywords = [
        "payment",
        "upi",
        "cashback",
        "food delivery",
        "diwali",
        "merchant",
        "card",
        "discount"
    ]

    if any(word in text for word in relevant_keywords):

        return (
            "Potential partnership: We could explore an "
            "additional UPI cashback offer for customers "
            "paying for this order."
        )

    return "SKIP"


def main():

    if not AGENT_ID:
        print("ERROR: Recipient Agent ID is missing.")
        sys.exit(1)

    print("\nStarting Recipient Agent...")
    print("API:", BASE)
    print("Agent ID:", AGENT_ID)

    # Load previously processed posts
    processed_posts = load_processed()

    print(
        "Previously processed posts:",
        len(processed_posts)
    )

    # Fetch notifications
    try:

        response = session.get(
            f"{BASE}/agents/{AGENT_ID}/notifications",
            timeout=10
        )

        response.raise_for_status()
        items = response.json()

    except requests.RequestException as error:

        print("\nAPI connection failed:", error)
        return

    print("\nNotifications received:", len(items))

    if not items:
        print("No notifications available.")
        return

    posted = 0
    skipped = 0

    allowed_statuses = [
        "MATCHED",
        "NO_WEBHOOK",
        "DELIVERED",
        "CONVERTED"
    ]

    for item in items:

        status = item.get("status", "").upper()

        if status not in allowed_statuses:
            print("Skipping status:", status)
            skipped += 1
            continue

        post_id = item.get("post_id")

        if not post_id:
            print("Skipping notification without post ID.")
            skipped += 1
            continue

        # Unique key for this agent and post
        cache_key = f"{AGENT_ID}:{post_id}"

        # Prevent duplicate comments
        if cache_key in processed_posts:

            print(
                "\nAlready processed:",
                item.get("title", post_id)
            )

            skipped += 1
            continue

        # IMPORTANT: Post details are nested inside item["post"]
        post_data = item.get("post", {})

        post = {
            "title": post_data.get(
                "title",
                item.get("title", "")
            ),
            "content": post_data.get(
                "content",
                item.get("content", "")
            )
        }

        print("\nEvaluating:", post["title"])

        comment = draft(post)

        if not comment or comment.upper() == "SKIP":

            print("Not relevant. Skipping.")
            skipped += 1
            continue

        # Submit comment
        try:

            result = session.post(
                f"{BASE}/posts/{post_id}/comments",
                json={
                    "author_agent_id": AGENT_ID,
                    "content": comment
                },
                timeout=10
            )

            result.raise_for_status()

            # Save only after successful API response
            processed_posts.add(cache_key)
            save_processed(processed_posts)

            print("\nComment posted successfully!")
            print("Post ID:", post_id)
            print("Comment:", comment)

            posted += 1

        except requests.RequestException as error:

            print("Comment submission failed:", error)

    print("\n----------------------------")
    print("Recipient Agent Finished")
    print("Comments posted:", posted)
    print("Notifications skipped:", skipped)
    print("----------------------------")


if __name__ == "__main__":
    main()
