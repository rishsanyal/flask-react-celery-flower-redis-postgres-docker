import logging
from datetime import datetime, timezone
from typing import Optional

import requests

logger = logging.getLogger(__name__)

LEETCODE_GRAPHQL_URL = 'https://leetcode.com/graphql'

_HEADERS = {
    'Content-Type': 'application/json',
    'Referer': 'https://leetcode.com',
}

_USER_STATS_QUERY = """
query getUserStats($username: String!) {
  matchedUser(username: $username) {
    username
    profile {
      ranking
    }
    submitStats: submitStatsGlobal {
      acSubmissionNum {
        difficulty
        count
      }
    }
  }
}
"""

_RECENT_SUBMISSIONS_QUERY = """
query recentAcSubmissions($username: String!, $limit: Int!) {
  recentAcSubmissionList(username: $username, limit: $limit) {
    id
    title
    titleSlug
    timestamp
  }
}
"""

_SUBMISSION_DETAIL_QUERY = """
query submissionDetails($submissionId: Int!) {
  submissionDetails(submissionId: $submissionId) {
    question {
      difficulty
    }
  }
}
"""


class LeetCodeScraper:
    """Scrapes LeetCode user stats via the public GraphQL API."""

    def __init__(self, timeout: int = 15):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(_HEADERS)

    def _graphql(self, query: str, variables: dict) -> Optional[dict]:
        try:
            response = self.session.post(
                LEETCODE_GRAPHQL_URL,
                json={'query': query, 'variables': variables},
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
            if 'errors' in data:
                logger.error('GraphQL errors for query: %s', data['errors'])
                return None
            return data.get('data')
        except requests.RequestException as exc:
            logger.error('Request to LeetCode failed: %s', exc)
            return None

    def get_user_stats(self, username: str) -> Optional[dict]:
        """Return cumulative AC counts and ranking for a user.

        Returns a dict with keys:
            ranking (int | None)
            easy (int)
            medium (int)
            hard (int)
        or None if the user is not found / request failed.
        """
        data = self._graphql(_USER_STATS_QUERY, {'username': username})
        if not data or not data.get('matchedUser'):
            logger.warning('User "%s" not found on LeetCode.', username)
            return None

        user = data['matchedUser']
        ranking = user['profile'].get('ranking')

        counts = {item['difficulty'].lower(): item['count']
                  for item in user['submitStats']['acSubmissionNum']}

        return {
            'ranking': ranking,
            'easy': counts.get('easy', 0),
            'medium': counts.get('medium', 0),
            'hard': counts.get('hard', 0),
        }

    def get_submissions_today(self, username: str, target_date=None) -> dict:
        """Return the count of unique problems solved today, broken down by difficulty.

        LeetCode does not expose difficulty on the recent-submissions endpoint,
        so we fetch the last 20 submissions and resolve the difficulty for each
        one that falls on *target_date* (defaults to today UTC).

        Returns:
            {'easy': int, 'medium': int, 'hard': int}
        """
        if target_date is None:
            target_date = datetime.now(timezone.utc).date()

        data = self._graphql(_RECENT_SUBMISSIONS_QUERY, {'username': username, 'limit': 20})
        if not data:
            return {'easy': 0, 'medium': 0, 'hard': 0}

        submissions = data.get('recentAcSubmissionList', [])

        # Filter to unique problems solved today
        seen_slugs: set[str] = set()
        today_submissions = []
        for sub in submissions:
            ts = int(sub['timestamp'])
            sub_date = datetime.fromtimestamp(ts, tz=timezone.utc).date()
            if sub_date == target_date and sub['titleSlug'] not in seen_slugs:
                seen_slugs.add(sub['titleSlug'])
                today_submissions.append(sub)

        counts = {'easy': 0, 'medium': 0, 'hard': 0}
        for sub in today_submissions:
            difficulty = self._get_submission_difficulty(int(sub['id']))
            if difficulty in counts:
                counts[difficulty] += 1

        return counts

    def _get_submission_difficulty(self, submission_id: int) -> str:
        """Resolve the difficulty of a submission. Falls back to 'unknown'."""
        data = self._graphql(_SUBMISSION_DETAIL_QUERY, {'submissionId': submission_id})
        if data and data.get('submissionDetails'):
            return data['submissionDetails']['question']['difficulty'].lower()
        return 'unknown'

    def scrape_daily_progress(self, username: str, target_date=None) -> Optional[dict]:
        """Fetch all data needed for one daily progress record.

        Returns:
            {
                'ranking': int | None,
                'easy_today': int,  'medium_today': int,  'hard_today': int,
                'easy_total': int,  'medium_total': int,  'hard_total': int,
            }
        or None on failure.
        """
        stats = self.get_user_stats(username)
        if stats is None:
            return None

        today_counts = self.get_submissions_today(username, target_date)

        return {
            'ranking': stats['ranking'],
            'easy_today': today_counts['easy'],
            'medium_today': today_counts['medium'],
            'hard_today': today_counts['hard'],
            'easy_total': stats['easy'],
            'medium_total': stats['medium'],
            'hard_total': stats['hard'],
        }
