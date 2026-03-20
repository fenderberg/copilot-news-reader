from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from database.connection import run_migrations
from services.scheduler_service import start_scheduler, stop_scheduler
from routers import feeds, articles, ai, newsletter, settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    run_migrations()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title="AI Nieuws Reader", lifespan=lifespan)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

app.include_router(feeds.router)
app.include_router(articles.router)
app.include_router(ai.router)
app.include_router(newsletter.router)
app.include_router(settings.router)


@app.get("/")
def root():
    return RedirectResponse("/articles/")
