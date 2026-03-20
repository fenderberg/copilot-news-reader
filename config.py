import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
USER_FOCUS = os.getenv("USER_FOCUS", "Microsoft AI, Microsoft Copilot, and enterprise AI adoption")
DB_PATH = os.getenv("DB_PATH", "rss_reader.db")
REFRESH_INTERVAL_MINUTES = int(os.getenv("REFRESH_INTERVAL_MINUTES", "60"))
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-6")

if not ANTHROPIC_API_KEY:
    print("WARNING: ANTHROPIC_API_KEY not set. AI features will be disabled.")
