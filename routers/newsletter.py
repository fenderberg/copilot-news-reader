import json
from fastapi import APIRouter, Request, Form
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates

from database.connection import db
import database.queries as q
from services.claude_service import generate_newsletter

router = APIRouter(prefix="/newsletter", tags=["newsletter"])
templates = Jinja2Templates(directory="templates")


@router.get("/", response_class=HTMLResponse)
def newsletter_page(request: Request):
    with db() as conn:
        # Show articles with score >= 6 or marked interesting
        articles = q.get_articles(conn, limit=200, min_score=6)
        interesting = q.get_articles(conn, limit=50, only_interesting=True)
        drafts = q.get_newsletters(conn)

    seen = set()
    combined = []
    for a in list(interesting) + list(articles):
        if a["id"] not in seen:
            seen.add(a["id"])
            d = dict(a)
            try:
                d["tags"] = json.loads(d["tags"]) if d.get("tags") else []
            except Exception:
                d["tags"] = []
            combined.append(d)

    return templates.TemplateResponse(
        "newsletter.html",
        {"request": request, "articles": combined, "drafts": drafts},
    )


@router.post("/generate", response_class=HTMLResponse)
def generate(
    request: Request,
    article_ids: str = Form(...),
    title: str = Form("Maandelijks AI Overzicht"),
):
    ids = [int(i) for i in article_ids.split(",") if i.strip()]
    if not ids:
        return HTMLResponse('<p class="error">Selecteer minimaal één artikel.</p>')

    with db() as conn:
        articles = [dict(q.get_article(conn, aid)) for aid in ids]

    body = generate_newsletter(articles, title)

    with db() as conn:
        draft_id = q.insert_newsletter(conn, title, body, json.dumps(ids))
        draft = q.get_newsletter(conn, draft_id)

    return templates.TemplateResponse(
        "partials/newsletter_draft.html",
        {"request": request, "draft": dict(draft)},
    )


@router.get("/{draft_id}/download")
def download(draft_id: int):
    with db() as conn:
        draft = q.get_newsletter(conn, draft_id)
    if not draft:
        return HTMLResponse("Niet gevonden", status_code=404)
    filename = f"nieuwsbrief_{draft_id}.md"
    return Response(
        content=draft["body_markdown"],
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
