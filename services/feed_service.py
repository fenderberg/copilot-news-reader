import feedparser
import time
from datetime import datetime
from typing import Optional
from bs4 import BeautifulSoup

from database.connection import db
import database.queries as q


def strip_html(html: str) -> str:
    if not html:
        return ""
    return BeautifulSoup(html, "html.parser").get_text(separator=" ", strip=True)


def parse_date(entry) -> Optional[str]:
    if hasattr(entry, "published_parsed") and entry.published_parsed:
        try:
            return datetime(*entry.published_parsed[:6]).isoformat()
        except Exception:
            pass
    if hasattr(entry, "updated_parsed") and entry.updated_parsed:
        try:
            return datetime(*entry.updated_parsed[:6]).isoformat()
        except Exception:
            pass
    return None


def fetch_and_store_feed(feed_id: int, url: str) -> dict:
    """Fetch a single RSS feed and store new articles. Returns result summary."""
    parsed = feedparser.parse(url)

    if parsed.get("bozo") and not parsed.get("entries"):
        error = str(parsed.get("bozo_exception", "Unknown parse error"))
        with db() as conn:
            q.update_feed_meta(conn, feed_id, None, None, error=error)
        return {"feed_id": feed_id, "new_articles": 0, "error": error}

    feed_title = parsed.feed.get("title") or url
    feed_desc = parsed.feed.get("description") or parsed.feed.get("subtitle") or ""

    new_count = 0
    with db() as conn:
        q.update_feed_meta(conn, feed_id, feed_title, strip_html(feed_desc))
        for entry in parsed.entries:
            guid = entry.get("id") or entry.get("link", "")
            title = entry.get("title", "(geen titel)")
            link = entry.get("link", "")
            description = strip_html(entry.get("summary") or entry.get("description") or "")
            pub_date = parse_date(entry)

            before = conn.execute("SELECT COUNT(*) FROM articles WHERE feed_id=? AND guid=?",
                                  (feed_id, guid)).fetchone()[0]
            q.upsert_article(conn, feed_id, guid, title, link, description, pub_date)
            after = conn.execute("SELECT COUNT(*) FROM articles WHERE feed_id=? AND guid=?",
                                 (feed_id, guid)).fetchone()[0]
            if after > before:
                new_count += 1

    return {"feed_id": feed_id, "new_articles": new_count, "error": None}


def add_feed(url: str) -> dict:
    """Add a new feed by URL. Returns the new feed record."""
    with db() as conn:
        feed_id = q.insert_feed(conn, url)

    result = fetch_and_store_feed(feed_id, url)

    with db() as conn:
        feed = q.get_feed(conn, feed_id)
        return dict(feed) if feed else {"id": feed_id, "url": url, **result}


def refresh_all_feeds() -> list:
    """Refresh all active feeds. Returns list of result summaries."""
    with db() as conn:
        feeds = q.get_all_feeds(conn)

    results = []
    for feed in feeds:
        result = fetch_and_store_feed(feed["id"], feed["url"])
        results.append(result)
        time.sleep(0.5)  # be polite to servers

    return results


def refresh_feed(feed_id: int) -> dict:
    with db() as conn:
        feed = q.get_feed(conn, feed_id)
    if not feed:
        return {"error": "Feed not found"}
    return fetch_and_store_feed(feed_id, feed["url"])
