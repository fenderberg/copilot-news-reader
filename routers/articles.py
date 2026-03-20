import json
from fastapi import APIRouter, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from database.connection import db
import database.queries as q

router = APIRouter(prefix="/articles", tags=["articles"])
templates = Jinja2Templates(directory="templates")


def _enrich(article) -> dict:
    """Convert a sqlite Row to a dict and parse JSON tags."""
    a = dict(article)
    if a.get("tags"):
        try:
            a["tags"] = json.loads(a["tags"])
        except Exception:
            a["tags"] = []
    else:
        a["tags"] = []
    return a


@router.get("/", response_class=HTMLResponse)
def article_list(
    request: Request,
    feed_id: int = None,
    min_score: int = None,
    interesting: bool = False,
    limit: int = 100,
):
    with db() as conn:
        articles = q.get_articles(conn, feed_id=feed_id, limit=limit,
                                  only_interesting=interesting, min_score=min_score)
        feeds = q.get_all_feeds(conn)
        stats = q.get_stats(conn)

    articles = [_enrich(a) for a in articles]

    if request.headers.get("HX-Request"):
        return templates.TemplateResponse(
            "partials/article_list.html",
            {"request": request, "articles": articles},
        )

    return templates.TemplateResponse(
        "index.html",
        {"request": request, "articles": articles, "feeds": feeds, "stats": stats,
         "filter_feed": feed_id, "filter_score": min_score, "filter_interesting": interesting},
    )


@router.post("/{article_id}/feedback")
def save_feedback(
    article_id: int,
    request: Request,
    is_interesting: int = Form(0),
    reason: str = Form(""),
):
    with db() as conn:
        q.upsert_feedback(conn, article_id, is_interesting, reason or None)
        article = q.get_article(conn, article_id)

    a = _enrich(article)
    return templates.TemplateResponse(
        "partials/article_card.html",
        {"request": request, "article": a, "feedback_saved": True},
    )
