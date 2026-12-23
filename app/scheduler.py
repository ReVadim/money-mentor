from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler

from .debits import process_pending


def process_all(app) -> None:
    with app.state.db.connect() as conn:
        process_pending(conn)


def start_scheduler(app) -> None:
    settings = app.state.settings
    if not settings.scheduler_enabled:
        return
    scheduler = BackgroundScheduler(timezone=str(ZoneInfo(settings.timezone)))
    scheduler.add_job(
        process_all,
        args=(app,),
        trigger="interval",
        seconds=60,
        id="debits-minute",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    scheduler.start()
    app.state.scheduler = scheduler


def shutdown_scheduler(app) -> None:
    scheduler = getattr(app.state, "scheduler", None)
    if scheduler is not None:
        scheduler.shutdown(wait=False)
