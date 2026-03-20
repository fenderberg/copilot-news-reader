import json
from fastapi import APIRouter, Request, BackgroundTasks
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from database.connection import db
import database.queries as q
from services.claude_service import process_article, process_all_unprocessed

router = APIRouter(prefix="/ai", tags=["ai"])
templates = Jinja2Templates(directory="templates")


def _enrich(article) -> dict:
    a = dict(article)
    if a.get("tags"):
        try:
            a["tags"] = json.loads(a["tags"])
        except Exception:
            a["tags"] = []
    else:
        a["tags"] = []
    return a


@router.post("/process/{article_id}", response_class=HTMLResponse)
def process_one(article_id: int, request: Request):
    try:
        process_article(article_id)
    except Exception as e:
        return HTMLResponse(f'<p class="error">Fout: {e}</p>')

    with db() as conn:
        article = q.get_article(conn, article_id)

    a = _enrich(article)
    return templates.TemplateResponse(
        "partials/article_card.html",
        {"request": request, "article": a},
    )


@router.post("/process-all", response_class=HTMLResponse)
def process_all(background_tasks: BackgroundTasks):
    background_tasks.add_task(process_all_unprocessed)
    return HTMLResponse('<span class="badge badge-ok">AI verwerking gestart…</span>')
