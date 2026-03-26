from datetime import datetime, date

from app import sql_db


class LeetCodeUser(sql_db.Model):
    """Tracks which LeetCode users to scrape daily."""

    __tablename__ = 'leetcode_users'
    __table_args__ = {'extend_existing': True}

    id = sql_db.Column(sql_db.Integer, primary_key=True)
    username = sql_db.Column(sql_db.String(80), unique=True, nullable=False)
    is_active = sql_db.Column(sql_db.Boolean, default=True, nullable=False)
    created_at = sql_db.Column(sql_db.DateTime, default=datetime.utcnow, nullable=False)

    progress_entries = sql_db.relationship(
        'LeetCodeDailyProgress', backref='leetcode_user', lazy=True, cascade='all, delete-orphan'
    )

    def __init__(self, username: str):
        self.username = username

    def __repr__(self) -> str:
        return f'<LeetCodeUser {self.username}>'

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'username': self.username,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat(),
        }


class LeetCodeDailyProgress(sql_db.Model):
    """Daily snapshot of a LeetCode user's progress for a single day."""

    __tablename__ = 'leetcode_daily_progress'
    __table_args__ = (
        sql_db.UniqueConstraint('user_id', 'scrape_date', name='uq_user_scrape_date'),
        {'extend_existing': True},
    )

    id = sql_db.Column(sql_db.Integer, primary_key=True)
    user_id = sql_db.Column(
        sql_db.Integer, sql_db.ForeignKey('leetcode_users.id', ondelete='CASCADE'), nullable=False
    )
    scrape_date = sql_db.Column(sql_db.Date, nullable=False, default=date.today)

    # Problems solved specifically today (from recent submissions)
    easy_solved_today = sql_db.Column(sql_db.Integer, default=0, nullable=False)
    medium_solved_today = sql_db.Column(sql_db.Integer, default=0, nullable=False)
    hard_solved_today = sql_db.Column(sql_db.Integer, default=0, nullable=False)
    total_solved_today = sql_db.Column(sql_db.Integer, default=0, nullable=False)

    # Cumulative totals snapshot at time of scrape
    easy_solved_total = sql_db.Column(sql_db.Integer, default=0, nullable=False)
    medium_solved_total = sql_db.Column(sql_db.Integer, default=0, nullable=False)
    hard_solved_total = sql_db.Column(sql_db.Integer, default=0, nullable=False)
    total_solved_total = sql_db.Column(sql_db.Integer, default=0, nullable=False)

    ranking = sql_db.Column(sql_db.Integer, nullable=True)
    scraped_at = sql_db.Column(sql_db.DateTime, default=datetime.utcnow, nullable=False)

    def __init__(
        self,
        user_id: int,
        scrape_date: date,
        easy_solved_today: int = 0,
        medium_solved_today: int = 0,
        hard_solved_today: int = 0,
        easy_solved_total: int = 0,
        medium_solved_total: int = 0,
        hard_solved_total: int = 0,
        ranking: int = None,
    ):
        self.user_id = user_id
        self.scrape_date = scrape_date
        self.easy_solved_today = easy_solved_today
        self.medium_solved_today = medium_solved_today
        self.hard_solved_today = hard_solved_today
        self.total_solved_today = easy_solved_today + medium_solved_today + hard_solved_today
        self.easy_solved_total = easy_solved_total
        self.medium_solved_total = medium_solved_total
        self.hard_solved_total = hard_solved_total
        self.total_solved_total = easy_solved_total + medium_solved_total + hard_solved_total
        self.ranking = ranking

    def __repr__(self) -> str:
        return f'<LeetCodeDailyProgress user_id={self.user_id} date={self.scrape_date}>'

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'user_id': self.user_id,
            'scrape_date': self.scrape_date.isoformat(),
            'today': {
                'easy': self.easy_solved_today,
                'medium': self.medium_solved_today,
                'hard': self.hard_solved_today,
                'total': self.total_solved_today,
            },
            'cumulative': {
                'easy': self.easy_solved_total,
                'medium': self.medium_solved_total,
                'hard': self.hard_solved_total,
                'total': self.total_solved_total,
            },
            'ranking': self.ranking,
            'scraped_at': self.scraped_at.isoformat(),
        }
