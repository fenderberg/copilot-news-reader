from apscheduler.schedulers.background import BackgroundScheduler
import config
from services.feed_service import refresh_all_feeds

_scheduler: BackgroundScheduler = None


def start_scheduler():
    global _scheduler
    _scheduler = BackgroundScheduler()
    _scheduler.add_job(
        refresh_all_feeds,
        trigger="interval",
        minutes=config.REFRESH_INTERVAL_MINUTES,
        id="refresh_feeds",
        replace_existing=True,
    )
    _scheduler.start()
    print(f"Scheduler started — feeds refresh every {config.REFRESH_INTERVAL_MINUTES} minutes")


def stop_scheduler():
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
