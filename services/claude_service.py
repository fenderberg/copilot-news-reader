import json
import anthropic

import config
from database.connection import db
import database.queries as q

_client = None


def get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        if not config.ANTHROPIC_API_KEY:
            raise RuntimeError("ANTHROPIC_API_KEY is not configured")
        _client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _client


TAGS = ["Copilot Update", "Azure AI", "Industry News", "Competitor", "Research"]

SYSTEM_PROMPT = """You are an intelligent news curator for a Microsoft AI and Copilot champion.
Your job is to evaluate RSS articles and return a JSON object.
Return ONLY valid JSON, no markdown, no commentary."""


def _build_user_prompt(title: str, description: str, recent_interests: list) -> str:
    interest_block = ""
    if recent_interests:
        items = "\n".join(
            f'  - "{r["original_title"]}" — reason: {r["reason"]}'
            for r in recent_interests
        )
        interest_block = f"\nRecent articles the user found interesting and why:\n{items}\n"

    return f"""Evaluate this RSS article for a professional leading a Microsoft Copilot Champions team.
User focus: {config.USER_FOCUS}
{interest_block}
Article title: {title}
Article description (max 1500 chars): {description[:1500]}

Return a JSON object with exactly these keys:
{{
  "rewritten_title": "neutral, informative headline under 12 words (no clickbait)",
  "relevance_score": <integer 1-10, 10 = highly relevant to {config.USER_FOCUS}>,
  "summary": "2-3 sentence neutral summary of the article",
  "takeaway": "one-line actionable insight for a Copilot Champions team lead",
  "tags": ["pick 1-3 from: Copilot Update, Azure AI, Industry News, Competitor, Research"]
}}"""


def process_article(article_id: int) -> dict:
    """Call Claude to enrich a single article. Returns the AI fields dict."""
    with db() as conn:
        article = q.get_article(conn, article_id)
        recent_interests = q.get_recent_interesting(conn, limit=5)

    if not article:
        raise ValueError(f"Article {article_id} not found")

    client = get_client()
    prompt = _build_user_prompt(
        article["original_title"],
        article["description"] or "",
        recent_interests,
    )

    message = client.messages.create(
        model=config.CLAUDE_MODEL,
        max_tokens=1024,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = message.content[0].text.strip()
    # Strip markdown code fences if model wraps the JSON
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]

    result = json.loads(raw)

    # Validate and clamp score
    score = int(result.get("relevance_score", 5))
    score = max(1, min(10, score))

    tags = result.get("tags", [])
    if isinstance(tags, list):
        tags = [t for t in tags if t in TAGS]
    else:
        tags = []

    ai_data = {
        "rewritten_title": result.get("rewritten_title", article["original_title"]),
        "relevance_score": score,
        "summary": result.get("summary", ""),
        "takeaway": result.get("takeaway", ""),
        "tags": json.dumps(tags),
    }

    with db() as conn:
        q.update_article_ai(conn, article_id, **ai_data)

    return ai_data


def process_batch(article_ids: list) -> list:
    """Process multiple articles sequentially. Returns list of results."""
    results = []
    for aid in article_ids:
        try:
            result = process_article(aid)
            results.append({"article_id": aid, "status": "ok", **result})
        except Exception as e:
            results.append({"article_id": aid, "status": "error", "error": str(e)})
    return results


def process_all_unprocessed(limit: int = 50) -> list:
    with db() as conn:
        articles = q.get_unprocessed_articles(conn, limit=limit)
    return process_batch([a["id"] for a in articles])


def generate_newsletter(selected_articles: list, title: str) -> str:
    """Generate a newsletter markdown draft from a list of article dicts."""
    client = get_client()

    articles_block = "\n\n".join(
        f"### {a['rewritten_title'] or a['original_title']}\n"
        f"Tags: {a['tags'] or '[]'}\n"
        f"Summary: {a['summary'] or a['description'] or ''}\n"
        f"Takeaway: {a['takeaway'] or ''}\n"
        f"Link: {a['link']}"
        for a in selected_articles
    )

    prompt = f"""Create a professional internal newsletter in Dutch for the Microsoft Copilot Champions team.
Title: {title}
User focus: {config.USER_FOCUS}

Articles to include:
{articles_block}

Format the newsletter in Markdown:
- Start with a short intro paragraph (2-3 sentences) summarizing key themes
- Group articles by tag category
- For each article: bold headline, 2-sentence summary, link
- End with a brief "Wat betekent dit voor ons?" (What does this mean for us?) section
- Professional but accessible tone, in Dutch
- Keep it concise — this is for a monthly team update email"""

    message = client.messages.create(
        model=config.CLAUDE_MODEL,
        max_tokens=3000,
        messages=[{"role": "user", "content": prompt}],
    )

    return message.content[0].text.strip()
