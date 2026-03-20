from fastapi import APIRouter, Request, Form, BackgroundTasks
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from database.connection import db
import database.queries as q
from services.feed_service import add_feed, refresh_feed, refresh_all_feeds

router = APIRouter(prefix="/feeds", tags=["feeds"])
templates = Jinja2Templates(directory="templates")


@router.get("/", response_class=HTMLResponse)
def feed_list(request: Request):
    with db() as conn:
        feeds = q.get_all_feeds(conn)
    return templates.TemplateResponse("feeds.html", {"request": request, "feeds": feeds})


@router.post("/add")
def add_feed_route(request: Request, url: str = Form(...), background_tasks: BackgroundTasks = None):
    add_feed(url)
    if request.headers.get("HX-Request"):
        with db() as conn:
            feeds = q.get_all_feeds(conn)
        return templates.TemplateResponse(
            "partials/feed_list.html", {"request": request, "feeds": feeds}
        )
    return RedirectResponse("/feeds/", status_code=303)


@router.post("/{feed_id}/delete")
def delete_feed(feed_id: int, request: Request):
    with db() as conn:
        q.delete_feed(conn, feed_id)
    if request.headers.get("HX-Request"):
        with db() as conn:
            feeds = q.get_all_feeds(conn)
        return templates.TemplateResponse(
            "partials/feed_list.html", {"request": request, "feeds": feeds}
        )
    return RedirectResponse("/feeds/", status_code=303)


@router.post("/{feed_id}/refresh")
def refresh_one(feed_id: int, request: Request):
    result = refresh_feed(feed_id)
    if request.headers.get("HX-Request"):
        return HTMLResponse(
            f'<span class="badge badge-ok">+{result.get("new_articles", 0)} nieuw</span>'
        )
    return RedirectResponse("/feeds/", status_code=303)


@router.post("/refresh-all")
def refresh_all(request: Request, background_tasks: BackgroundTasks):
    background_tasks.add_task(refresh_all_feeds)
    if request.headers.get("HX-Request"):
        return HTMLResponse('<span class="badge badge-ok">Vernieuwen gestart…</span>')
    return RedirectResponse("/", status_code=303)
