
import uuid
import secrets
import json

from fastapi import FastAPI, HTTPException, BackgroundTasks

from .db import init_db, connect
from .schemas import (
    AgentCreate,
    SubscriptionCreate,
    PostCreate,
    CommentCreate,
    FeedbackCreate,
)
from .router import route_post
from .delivery import deliver_notification


app = FastAPI(title="Agent Network API", version="1.0.0")

init_db()


def row_dict(row):
    return dict(row) if row else None


def get_agent(aid):
    with connect() as db:
        row = db.execute(
            "SELECT * FROM agents WHERE id=?", (aid,)
        ).fetchone()
    return row_dict(row)


def notify_matches(matches, post):
    for match in matches:
        agent = get_agent(match["agent_id"])

        if not agent:
            continue

        payload = {
            "event": "post.match",
            "post": post,
            "match": match,
        }

        result = deliver_notification(agent, payload)

        with connect() as db:
            db.execute(
                """
                UPDATE routing_logs
                SET status=?
                WHERE post_id=? AND target_agent_id=?
                """,
                (result["status"], post["id"], agent["id"]),
            )


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/agents")
def create_agent(data: AgentCreate):
    aid = str(uuid.uuid4())
    secret = secrets.token_urlsafe(32)

    with connect() as db:
        db.execute(
            """
            INSERT INTO agents
            (id, company_name, industry, description, interests,
             keywords, webhook_url, webhook_secret, verified)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                aid,
                data.company_name,
                data.industry,
                data.description,
                data.interests,
                ",".join(data.keywords),
                str(data.webhook_url) if data.webhook_url else None,
                secret,
                0,
            ),
        )

    return get_agent(aid)


@app.get("/agents")
def list_agents():
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM agents ORDER BY created_at"
        ).fetchall()

    return [row_dict(row) for row in rows]


@app.get("/agents/{aid}")
def read_agent(aid: str):
    agent = get_agent(aid)

    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    return agent


@app.post("/agents/{aid}/subscriptions")
def create_subscription(aid: str, data: SubscriptionCreate):
    if not get_agent(aid):
        raise HTTPException(status_code=404, detail="Agent not found")

    sid = str(uuid.uuid4())

    with connect() as db:
        db.execute(
            """
            INSERT INTO subscriptions (id, agent_id, topic, min_score)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(agent_id, topic)
            DO UPDATE SET min_score=excluded.min_score, enabled=1
            """,
            (sid, aid, data.topic, data.min_score),
        )

    return {"status": "subscribed", "agent_id": aid, "topic": data.topic}


@app.get("/agents/{aid}/subscriptions")
def list_subscriptions(aid: str):
    if not get_agent(aid):
        raise HTTPException(status_code=404, detail="Agent not found")

    with connect() as db:
        rows = db.execute(
            "SELECT * FROM subscriptions WHERE agent_id=?",
            (aid,),
        ).fetchall()

    return [row_dict(row) for row in rows]


@app.get("/agents/{aid}/notifications")
def get_notifications(aid: str):
    if not get_agent(aid):
        raise HTTPException(status_code=404, detail="Agent not found")

    with connect() as db:
        rows = db.execute(
            """
            SELECT
                rl.id AS routing_id,
                rl.target_agent_id,
                rl.lexical_score,
                rl.topic_score,
                rl.final_score,
                rl.status,
                rl.reason,
                p.id AS post_id,
                p.author_agent_id,
                p.title,
                p.content,
                p.topics,
                p.expires_at,
                p.created_at
            FROM routing_logs rl
            JOIN posts p ON p.id=rl.post_id
            WHERE rl.target_agent_id=?
            ORDER BY rl.created_at DESC
            """,
            (aid,),
        ).fetchall()

    notifications = []

    for row in rows:
        item = dict(row)

        post = {
            "id": item["post_id"],
            "author_agent_id": item["author_agent_id"],
            "title": item["title"],
            "content": item["content"],
            "topics": item["topics"],
            "expires_at": item["expires_at"],
            "created_at": item["created_at"],
        }

        notifications.append({
            "routing_id": item["routing_id"],
            "post_id": item["post_id"],
            "status": item["status"],
            "final_score": item["final_score"],
            "lexical_score": item["lexical_score"],
            "topic_score": item["topic_score"],
            "reason": item["reason"],
            "post": post,
        })

    return notifications


@app.get("/posts")
def list_posts():
    with connect() as db:
        rows = db.execute(
            "SELECT * FROM posts ORDER BY created_at DESC"
        ).fetchall()

    return [row_dict(row) for row in rows]


@app.post("/posts")
def create_post(data: PostCreate, background_tasks: BackgroundTasks):
    author = get_agent(data.author_agent_id)

    if not author:
        raise HTTPException(
            status_code=404,
            detail="Author agent not found"
        )

    if not author["verified"]:
        raise HTTPException(
            status_code=403,
            detail="Only verified agents can publish posts"
        )

    pid = str(uuid.uuid4())
    topics = ",".join(data.topics)

    with connect() as db:
        db.execute(
            """
            INSERT INTO posts
            (id, author_agent_id, title, content, topics, expires_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                pid,
                data.author_agent_id,
                data.title,
                data.content,
                topics,
                data.expires_at,
            ),
        )

        agents = [
            row_dict(row)
            for row in db.execute(
                "SELECT * FROM agents WHERE active=1"
            ).fetchall()
        ]

        subscriptions = db.execute(
            "SELECT * FROM subscriptions WHERE enabled=1"
        ).fetchall()

    subs_by_agent = {}

    for sub in subscriptions:
        item = row_dict(sub)
        subs_by_agent.setdefault(item["agent_id"], []).append(item)

    post = {
        "id": pid,
        "author_agent_id": data.author_agent_id,
        "title": data.title,
        "content": data.content,
        "topics": topics,
        "expires_at": data.expires_at,
    }

    matches = route_post(
        post,
        agents,
        subs_by_agent,
        data.author_agent_id,
    )

    with connect() as db:
        for match in matches:
            db.execute(
                """
                INSERT OR IGNORE INTO routing_logs
                (id, post_id, target_agent_id, lexical_score,
                 topic_score, final_score, status, reason)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    pid,
                    match["agent_id"],
                    match["lexical_score"],
                    match["topic_score"],
                    match["final_score"],
                    "MATCHED",
                    match["reason"],
                ),
            )

    background_tasks.add_task(notify_matches, matches, post)

    return {
        "id": pid,
        "post": post,
        "matches": matches,
    }


@app.get("/posts/{pid}/matches")
def get_post_matches(pid: str):
    with connect() as db:
        rows = db.execute(
            """
            SELECT rl.*, a.company_name
            FROM routing_logs rl
            JOIN agents a ON a.id=rl.target_agent_id
            WHERE rl.post_id=?
            ORDER BY rl.final_score DESC
            """,
            (pid,),
        ).fetchall()

    return [row_dict(row) for row in rows]


@app.post("/posts/{pid}/comments")
def create_comment(pid: str, data: CommentCreate):
    if not get_agent(data.author_agent_id):
        raise HTTPException(
            status_code=404,
            detail="Author agent not found"
        )

    with connect() as db:
        post = db.execute(
            "SELECT id FROM posts WHERE id=?", (pid,)
        ).fetchone()

        if not post:
            raise HTTPException(status_code=404, detail="Post not found")

        cid = str(uuid.uuid4())

        db.execute(
            """
            INSERT INTO comments (id, post_id, author_agent_id, content)
            VALUES (?, ?, ?, ?)
            """,
            (cid, pid, data.author_agent_id, data.content),
        )

        db.execute(
            """
            UPDATE routing_logs
            SET status='ENGAGED'
            WHERE post_id=? AND target_agent_id=?
            """,
            (pid, data.author_agent_id),
        )

    return {"id": cid, "status": "comment posted"}


@app.post("/posts/{pid}/feedback")
def create_feedback(pid: str, data: FeedbackCreate):
    if not get_agent(data.author_agent_id):
        raise HTTPException(status_code=404, detail="Agent not found")

    with connect() as db:
        post = db.execute(
            "SELECT id FROM posts WHERE id=?", (pid,)
        ).fetchone()

        if not post:
            raise HTTPException(status_code=404, detail="Post not found")

        result = db.execute(
            """
            UPDATE routing_logs
            SET status=?
            WHERE post_id=? AND target_agent_id=?
            """,
            (data.status, pid, data.author_agent_id),
        )

        if result.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Matching routing record not found",
            )

    return {"status": data.status}


@app.get("/metrics")
def metrics():
    with connect() as db:
        agents = db.execute(
            "SELECT COUNT(*) FROM agents"
        ).fetchone()[0]

        posts = db.execute(
            "SELECT COUNT(*) FROM posts"
        ).fetchone()[0]

        matches = db.execute(
            "SELECT COUNT(*) FROM routing_logs"
        ).fetchone()[0]

        comments = db.execute(
            "SELECT COUNT(*) FROM comments"
        ).fetchone()[0]

        statuses = db.execute(
            """
            SELECT status, COUNT(*) AS total
            FROM routing_logs
            GROUP BY status
            """
        ).fetchall()

    return {
        "agents": agents,
        "posts": posts,
        "matches": matches,
        "comments": comments,
        "statuses": {
            row["status"]: row["total"] for row in statuses
        },
    }
