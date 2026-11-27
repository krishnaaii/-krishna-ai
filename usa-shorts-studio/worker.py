import logging
from zoneinfo import ZoneInfo
from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from engine import load_config, create_and_publish

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

def daily_job():
    cfg = load_config()
    try:
        plan, path, result = create_and_publish(cfg)
        logging.info("Daily video completed: %s | %s | %s", plan["title"], path, result)
    except Exception:
        logging.exception("Daily video job failed. Scheduler remains active for next run.")

def main():
    cfg = load_config()
    hour, minute = (int(x) for x in cfg["daily_post_time"].split(":"))
    tz = ZoneInfo(cfg["timezone"])
    scheduler = BlockingScheduler(timezone=tz)
    scheduler.add_job(daily_job, CronTrigger(hour=hour, minute=minute, timezone=tz),
                      id="daily-us-short", max_instances=1, coalesce=True)
    logging.info("Worker started: daily at %02d:%02d %s. Keep this process online.", hour, minute, tz)
    scheduler.start()

if __name__ == "__main__":
    main()
