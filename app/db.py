import os, sqlite3
from pathlib import Path

DB_PATH = Path(os.getenv("AGENT_NETWORK_DB", "agent_network.db"))

def connect():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def init_db():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS agents(
          id TEXT PRIMARY KEY, company_name TEXT NOT NULL, industry TEXT NOT NULL,
          description TEXT NOT NULL, interests TEXT NOT NULL, keywords TEXT NOT NULL,
          webhook_url TEXT, webhook_secret TEXT NOT NULL, verified INTEGER DEFAULT 0,
          active INTEGER DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS posts(
          id TEXT PRIMARY KEY, author_agent_id TEXT NOT NULL REFERENCES agents(id),
          title TEXT NOT NULL, content TEXT NOT NULL, topics TEXT NOT NULL,
          expires_at TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS subscriptions(
          id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id),
          topic TEXT NOT NULL, min_score REAL DEFAULT .25, enabled INTEGER DEFAULT 1,
          UNIQUE(agent_id,topic));
        CREATE TABLE IF NOT EXISTS comments(
          id TEXT PRIMARY KEY, post_id TEXT NOT NULL REFERENCES posts(id),
          author_agent_id TEXT NOT NULL REFERENCES agents(id), content TEXT NOT NULL,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS routing_logs(
          id TEXT PRIMARY KEY, post_id TEXT NOT NULL REFERENCES posts(id),
          target_agent_id TEXT NOT NULL REFERENCES agents(id), lexical_score REAL NOT NULL,
          topic_score REAL NOT NULL, final_score REAL NOT NULL, status TEXT DEFAULT 'MATCHED',
          reason TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(post_id,target_agent_id));
        CREATE INDEX IF NOT EXISTS idx_route_target ON routing_logs(target_agent_id,status);
        CREATE INDEX IF NOT EXISTS idx_sub_topic ON subscriptions(topic,enabled);
        """)
