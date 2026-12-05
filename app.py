import sqlite3
import hashlib
from datetime import datetime, timezone
from urllib.parse import urlparse

import feedparser
import requests
from bs4 import BeautifulSoup
from flask import Flask, flash, redirect, render_template, request, url_for

app = Flask(__name__)
app.secret_key = "change-this-secret-key"
DB_PATH = "news.db"
TIMEOUT = 12

DEFAULT_FEEDS = [
    ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("BBC Technology", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
    ("NPR News", "https://feeds.npr.org/1001/rss.xml"),
    ("The Guardian World", "https://www.theguardian.com/world/rss"),
]

CATEGORIES = ["All", "Technology", "Business", "Sports", "Health", "Entertainment", "Politics", "World", "Other"]

KEYWORDS = {
    "Technology": ["technology", "tech", "ai", "artificial intelligence", "software", "cyber", " smartphone", "computer"],
    "Business": ["business", "market", "stock", "economy", "company", "trade", "finance", "bank"],
    "Sports": ["sport", "football", "cricket", "tennis", "olympic", "match", "player", "tournament"],
    "Health": ["health", "medical", "doctor", "hospital", "disease", "vaccine", "medicine"],
    "Entertainment": ["movie", "film", "music", "actor", "actress", "celebrity", "series", "entertainment"],
    "Politics": ["politics", "election", "government", "minister", "parliament", "president", "policy"],
    "World": ["world", "international", "global", "country", "war", "climate", "earth"],
}

def connect_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with connect_db() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            url TEXT NOT NULL UNIQUE,
            last_updated TEXT,
            status TEXT DEFAULT 'Not fetched',
            error TEXT
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            url TEXT NOT NULL UNIQUE,
            source_name TEXT NOT NULL,
            published TEXT,
            category TEXT DEFAULT 'Other',
            summary TEXT,
            fetched_at TEXT NOT NULL
        )""")
        for name, url in DEFAULT_FEEDS:
            db.execute("INSERT OR IGNORE INTO sources(name, url) VALUES (?, ?)", (name, url))

def categorize(text):
    content = (text or "").lower()
    for category, words in KEYWORDS.items():
        if any(word in content for word in words):
            return category
    return "Other"

def clean_text(value):
    if not value:
        return ""
    return BeautifulSoup(str(value), "html.parser").get_text(" ", strip=True)

def parse_date(entry):
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        try:
            return datetime(*parsed[:6]).strftime("%Y-%m-%d %H:%M UTC")
        except (TypeError, ValueError):
            pass
    return entry.get("published") or entry.get("updated") or "Date unavailable"

def fetch_source(source):
    headers = {"User-Agent": "StudentNewsAggregator/1.0 (RSS reader; educational project)"}
    response = requests.get(source["url"], headers=headers, timeout=TIMEOUT)
    response.raise_for_status()
    parsed = feedparser.parse(response.content)
    if parsed.bozo and not parsed.entries:
        raise ValueError("The response could not be read as a valid RSS/Atom feed.")
    count = 0
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with connect_db() as db:
        for entry in parsed.entries[:60]:
            title = clean_text(entry.get("title", "")).strip()
            link = entry.get("link", "").strip()
            if not title or not link:
                continue
            summary = clean_text(entry.get("summary", entry.get("description", "")))[:500]
            category = categorize(title + " " + summary)
            db.execute("""INSERT OR IGNORE INTO articles
                (title, url, source_name, published, category, summary, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (title, link, source["name"], parse_date(entry), category, summary, now))
            if db.execute("SELECT changes()").fetchone()[0]:
                count += 1
        db.execute("UPDATE sources SET last_updated=?, status=?, error=NULL WHERE id=?",
                   (now, f"OK · {len(parsed.entries)} entries checked", source["id"]))
    return count

def refresh_all():
    with connect_db() as db:
        sources = db.execute("SELECT * FROM sources ORDER BY name").fetchall()
    added = 0
    failed = 0
    for source in sources:
        try:
            added += fetch_source(source)
        except (requests.RequestException, ValueError, OSError) as exc:
            failed += 1
            with connect_db() as db:
                db.execute("UPDATE sources SET status='Failed', error=? WHERE id=?",
                           (str(exc)[:250], source["id"]))
    return added, failed

@app.route("/")
def index():
    category = request.args.get("category", "All")
    search = request.args.get("q", "").strip()
    query = "SELECT * FROM articles WHERE 1=1"
    params = []
    if category in CATEGORIES and category != "All":
        query += " AND category=?"
        params.append(category)
    if search:
        query += " AND (title LIKE ? OR summary LIKE ? OR source_name LIKE ?)"
        params.extend([f"%{search}%"] * 3)
    query += " ORDER BY id DESC LIMIT 150"
    with connect_db() as db:
        articles = db.execute(query, params).fetchall()
        total = db.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
        sources = db.execute("SELECT * FROM sources ORDER BY name").fetchall()
        source_count = len(sources)
        failed_count = sum(1 for s in sources if s["status"] == "Failed")
    return render_template("index.html", articles=articles, categories=CATEGORIES,
                           selected=category, search=search, total=total,
                           source_count=source_count, failed_count=failed_count,
                           sources=sources)

@app.post("/refresh")
def refresh():
    added, failed = refresh_all()
    flash(f"Refresh complete: {added} new articles added; {failed} source(s) failed.", "success" if not failed else "warning")
    return redirect(url_for("index"))

@app.post("/sources")
def add_source():
    name = request.form.get("name", "").strip()
    url = request.form.get("url", "").strip()
    parsed = urlparse(url)
    if not name or parsed.scheme not in ("http", "https") or not parsed.netloc:
        flash("Enter a source name and a valid http/https RSS feed URL.", "error")
        return redirect(url_for("index"))
    try:
        with connect_db() as db:
            db.execute("INSERT INTO sources(name, url) VALUES (?, ?)", (name, url))
        flash("News source added successfully.", "success")
    except sqlite3.IntegrityError:
        flash("That feed URL is already in your source list.", "warning")
    return redirect(url_for("index"))

@app.post("/sources/<int:source_id>/delete")
def delete_source(source_id):
    with connect_db() as db:
        db.execute("DELETE FROM sources WHERE id=?", (source_id,))
    flash("Source removed. Previously collected articles are kept.", "success")
    return redirect(url_for("index"))

@app.context_processor
def inject_now():
    return {"year": datetime.now().year}

init_db()

if __name__ == "__main__":
    app.run(debug=True)
