from celery.schedules import crontab

beat_schedule = {
    # Original task — kept for compatibility
    'add-every-30-seconds': {
        'task': 'tasks.add',
        'schedule': 30.0,
        'args': (16, 16),
    },

    # Scrape all active LeetCode users every day at 19:00 UTC
    'scrape-leetcode-daily-7pm': {
        'task': 'tasks.scrape_all_leetcode_users',
        'schedule': crontab(hour=19, minute=0),
    },
}
