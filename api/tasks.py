import logging
import time
from datetime import date

from worker import celery

logger = logging.getLogger(__name__)


@celery.task(name='tasks.add')
def add(x: int, y: int) -> int:
    time.sleep(5)
    return x + y


@celery.task(name='tasks.scrape_leetcode_user', bind=True, max_retries=3)
def scrape_leetcode_user(self, username: str, target_date_iso: str = None):
    """Scrape one LeetCode user's progress for a given day and persist to Postgres.

    Args:
        username: LeetCode username to scrape.
        target_date_iso: ISO date string (YYYY-MM-DD). Defaults to today (UTC).
    """
    from app import create_app, sql_db
    from models.leetcode_models import LeetCodeUser, LeetCodeDailyProgress
    from scrapers.leetcode_scraper import LeetCodeScraper

    scrape_date = date.fromisoformat(target_date_iso) if target_date_iso else date.today()

    app = create_app()
    with app.app_context():
        user = LeetCodeUser.query.filter_by(username=username, is_active=True).first()
        if not user:
            logger.warning('LeetCode user "%s" not found or inactive — skipping.', username)
            return {'status': 'skipped', 'reason': 'user not found or inactive'}

        scraper = LeetCodeScraper()
        progress_data = scraper.scrape_daily_progress(username, scrape_date)

        if progress_data is None:
            logger.error('Scrape failed for user "%s" on %s — will retry.', username, scrape_date)
            raise self.retry(countdown=60)

        # Upsert: if we already have a record for this (user, date) update it
        existing = LeetCodeDailyProgress.query.filter_by(
            user_id=user.id, scrape_date=scrape_date
        ).first()

        if existing:
            existing.easy_solved_today = progress_data['easy_today']
            existing.medium_solved_today = progress_data['medium_today']
            existing.hard_solved_today = progress_data['hard_today']
            existing.total_solved_today = (
                progress_data['easy_today']
                + progress_data['medium_today']
                + progress_data['hard_today']
            )
            existing.easy_solved_total = progress_data['easy_total']
            existing.medium_solved_total = progress_data['medium_total']
            existing.hard_solved_total = progress_data['hard_total']
            existing.total_solved_total = (
                progress_data['easy_total']
                + progress_data['medium_total']
                + progress_data['hard_total']
            )
            existing.ranking = progress_data['ranking']
            record = existing
        else:
            record = LeetCodeDailyProgress(
                user_id=user.id,
                scrape_date=scrape_date,
                easy_solved_today=progress_data['easy_today'],
                medium_solved_today=progress_data['medium_today'],
                hard_solved_today=progress_data['hard_today'],
                easy_solved_total=progress_data['easy_total'],
                medium_solved_total=progress_data['medium_total'],
                hard_solved_total=progress_data['hard_total'],
                ranking=progress_data['ranking'],
            )
            sql_db.session.add(record)

        sql_db.session.commit()
        logger.info('Saved progress for "%s" on %s.', username, scrape_date)
        return {'status': 'ok', 'data': record.to_dict()}


@celery.task(name='tasks.scrape_all_leetcode_users')
def scrape_all_leetcode_users():
    """Daily task: scrape every active LeetCode user and persist today's progress."""
    from app import create_app
    from models.leetcode_models import LeetCodeUser

    app = create_app()
    with app.app_context():
        active_users = LeetCodeUser.query.filter_by(is_active=True).all()
        usernames = [u.username for u in active_users]

    logger.info('Scheduling daily scrape for %d user(s).', len(usernames))
    for username in usernames:
        scrape_leetcode_user.delay(username)

    return {'status': 'dispatched', 'users': usernames}
