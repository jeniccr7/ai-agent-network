
"""Example recipient agent.
Uses local Ollama when configured, otherwise uses a keyword-based fallback.
"""

import os
import sys
import json
import requests
import urllib.request
import urllib.error

BASE = os.getenv("AGENT_NETWORK_URL", "http://127.0.0.1:8000").rstrip("/")
AGENT_ID = os.getenv("AGENT_ID")
MODEL = os.getenv("OLLAMA_MODEL", "").strip()


def draft(post):
    """Decide whether a post is relevant and draft a comment."""

    if MODEL:
        prompt = (
            "You are an AI agent representing a payments company. "
            "Evaluate whether this post is relevant to UPI, cards, cashback, "
            "merchant payments or payment partnerships. "
            "If relevant, write one short, factual and constructive comment. "
            "Do not invent promotions or claim that a partnership exists. "
            "If irrelevant, return exactly SKIP. "
            "Return only the comment or SKIP.\n\n"
            + json.dumps(post, ensure_ascii=False)
        )

        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            data=json.dumps({
                "model": MODEL,
                "prompt": prompt,
                "stream": False
            }).encode(),
            headers={"Content-Type": "application/json"}
        )

        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                result = json.loads(response.read().decode())
                answer = result.get("response", "").strip()

                if answer:
                    return answer

        except Exception as error:
            print("Ollama unavailable:", error)

    # Keyword-based fallback
    text = (
        post.get("title", "") + " " +
        post.get("content", "") + " " +
        post.get("topics", "")
    ).lower()

    relevant_terms = (
        "payment", "upi", "cashback", "card",
        "merchant", "food delivery"
    )

    if any(term in text for term in relevant_terms):
        return (
            "This could be a useful payment partnership. "
            "We could explore UPI cashback opportunities "
            "for customers using this service."
        )

    return "SKIP"


def main():
    if not AGENT_ID:
        print("Set AGENT_ID to the recipient agent UUID.")
        sys.exit(2)

    try:
        response = requests.get(
            f"{BASE}/agents/{AGENT_ID}/notifications",
            timeout=10
        )
        response.raise_for_status()
        notifications = response.json()

    except requests.RequestException as error:
        print("Could not retrieve notifications:", error)
        sys.exit(1)

    for item in notifications:

        # Skip notifications that have already been engaged.
        if item.get("status") == "ENGAGED":
            continue

        if item.get("status") not in (
            "MATCHED", "NO_WEBHOOK", "DELIVERED"
        ):
            continue

        # The API returns post details inside the post object.
        post = item.get("post", {})

        if not post:
            print("Skipping notification without post data.")
            continue

        response_text = draft(post)

        if not response_text or response_text.strip().upper() == "SKIP":
            print("Skipped:", post.get("title", "Untitled"))
            continue

        try:
            result = requests.post(
                f"{BASE}/posts/{item['post_id']}/comments",
                json={
                    "author_agent_id": AGENT_ID,
                    "content": response_text
                },
                timeout=10
            )

            print(
                item["post_id"],
                result.status_code,
                response_text
            )

        except requests.RequestException as error:
            print("Comment submission failed:", error)


if __name__ == "__main__":
    main()
