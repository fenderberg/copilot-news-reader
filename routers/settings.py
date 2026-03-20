from pathlib import Path
from fastapi import APIRouter, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

import config
import services.claude_service as claude_service

router = APIRouter(prefix="/settings", tags=["settings"])
templates = Jinja2Templates(directory="templates")

ENV_PATH = Path(__file__).parent.parent / ".env"


def _read_env() -> dict:
    env = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip()
    return env


def _write_env(data: dict):
    lines = [f"{k}={v}" for k, v in data.items()]
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


@router.get("/", response_class=HTMLResponse)
def settings_page(request: Request, saved: bool = False):
    env = _read_env()
    api_key = env.get("ANTHROPIC_API_KEY", "")
    # Mask the key except last 4 chars
    masked = ("*" * (len(api_key) - 4) + api_key[-4:]) if len(api_key) > 4 else ""
    return templates.TemplateResponse("settings.html", {
        "request": request,
        "masked_key": masked,
        "has_key": bool(api_key and api_key != "your-api-key-here"),
        "user_focus": env.get("USER_FOCUS", config.USER_FOCUS),
        "refresh_interval": env.get("REFRESH_INTERVAL_MINUTES", str(config.REFRESH_INTERVAL_MINUTES)),
        "saved": saved,
    })


@router.post("/save")
def save_settings(
    request: Request,
    api_key: str = Form(""),
    user_focus: str = Form(""),
    refresh_interval: str = Form("60"),
):
    env = _read_env()

    if api_key and api_key.strip() and not set(api_key.strip()) == {"*"}:
        env["ANTHROPIC_API_KEY"] = api_key.strip()
        # Update in-memory config and reset Claude client
        config.ANTHROPIC_API_KEY = api_key.strip()
        claude_service._client = None  # force re-init on next call

    if user_focus.strip():
        env["USER_FOCUS"] = user_focus.strip()
        config.USER_FOCUS = user_focus.strip()

    if refresh_interval.strip().isdigit():
        env["REFRESH_INTERVAL_MINUTES"] = refresh_interval.strip()
        config.REFRESH_INTERVAL_MINUTES = int(refresh_interval.strip())

    _write_env(env)
    return RedirectResponse("/settings/?saved=true", status_code=303)
