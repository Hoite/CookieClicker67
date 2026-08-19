"""JSON-backed data manager for Cookie Clicker 67."""

import json
import logging
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from auth_utils import verify_password

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


class DatabaseManager:
    def __init__(self):
        self.base_dir = Path(__file__).resolve().parent
        self.leaderboard_path = self.base_dir / 'leaderboard.json'
        self.users_path = self.base_dir / 'users.json'
        self.user_games_path = self.base_dir / 'user_games.json'
        self.game_stats_path = self.base_dir / 'game_stats.json'
        self.game_cache_path = self.base_dir / 'game_cache.json'
        self._initialize_storage()

    def _initialize_storage(self):
        self._ensure_json_file(self.leaderboard_path, [])
        self._ensure_json_file(self.users_path, [])
        self._ensure_json_file(self.user_games_path, [])
        self._ensure_json_file(self.game_stats_path, [])
        self._ensure_json_file(self.game_cache_path, {})

    def _ensure_json_file(self, path, default_value):
        if not path.exists():
            self._write_json(path, default_value)

    def _read_json(self, path, default_value):
        try:
            with path.open('r', encoding='utf-8') as file_handle:
                data = json.load(file_handle)
            return data if data is not None else default_value
        except (FileNotFoundError, json.JSONDecodeError):
            self._write_json(path, default_value)
            return default_value

    def _write_json(self, path, value):
        with path.open('w', encoding='utf-8') as file_handle:
            json.dump(value, file_handle, ensure_ascii=False, indent=2)
            file_handle.write('\n')

    def _sorted_scores(self, scores, sort_by='cookies'):
        sort_map = {
            'cookies': 'cookies',
            'clicks': 'clicks',
            'cps': 'cps',
            'achievements': 'achievements',
            'play_time': 'play_time',
        }
        key_name = sort_map.get(sort_by, 'cookies')
        return sorted(scores, key=lambda entry: float(entry.get(key_name, 0) or 0), reverse=True)

    def save_score(self, name, emoji, cookies, clicks, cps, achievements, play_time):
        leaderboard = self._read_json(self.leaderboard_path, [])
        entry = {
            'name': name,
            'emoji': emoji,
            'cookies': int(cookies),
            'clicks': int(clicks),
            'cps': round(float(cps), 2),
            'achievements': int(achievements),
            'play_time': int(play_time),
            'timestamp': datetime.utcnow().isoformat(),
        }

        updated = False
        for index, score in enumerate(leaderboard):
            if score.get('name') == name:
                leaderboard[index] = entry
                updated = True
                break

        if not updated:
            leaderboard.append(entry)

        self._write_json(self.leaderboard_path, self._sorted_scores(leaderboard, 'cookies'))
        logger.info('✅ Score saved for %s: %s cookies', name, cookies)
        return name

    def get_leaderboard(self, limit=10, sort_by='cookies', skip=0):
        leaderboard = self._read_json(self.leaderboard_path, [])
        sorted_scores = self._sorted_scores(leaderboard, sort_by)
        return sorted_scores[skip:skip + limit]

    def search_leaderboard(self, username_query):
        leaderboard = self._read_json(self.leaderboard_path, [])
        query = username_query.lower()
        matches = [
            score for score in leaderboard
            if query in str(score.get('name', '')).lower()
        ]
        return self._sorted_scores(matches, 'cookies')[:10]

    def get_player_details(self, username):
        leaderboard = self._read_json(self.leaderboard_path, [])
        scores = [score for score in leaderboard if score.get('name') == username]
        if not scores:
            return None

        scores = sorted(scores, key=lambda score: score.get('timestamp', ''), reverse=True)
        best_score = scores[0]
        return {
            'username': username,
            'best_score': best_score,
            'total_games': len(scores),
            'all_scores': scores,
            'average_cookies': sum(int(score.get('cookies', 0)) for score in scores) / len(scores),
            'total_achievements': sum(int(score.get('achievements', 0)) for score in scores),
        }

    def get_player_rank(self, cookies):
        leaderboard = self._read_json(self.leaderboard_path, [])
        rank = sum(1 for score in leaderboard if int(score.get('cookies', 0)) > int(cookies)) + 1
        return rank

    def get_top_players_count(self):
        leaderboard = self._read_json(self.leaderboard_path, [])
        return len(leaderboard)

    def save_game_stats(self, player_name, stats):
        game_stats = self._read_json(self.game_stats_path, [])
        entry = {
            'player_name': player_name,
            'stats': stats,
            'timestamp': datetime.utcnow().isoformat(),
            'updated_at': datetime.utcnow().isoformat(),
        }

        for index, item in enumerate(game_stats):
            if item.get('player_name') == player_name:
                game_stats[index] = entry
                break
        else:
            game_stats.append(entry)

        self._write_json(self.game_stats_path, game_stats)
        return True

    def get_game_stats(self, player_name):
        game_stats = self._read_json(self.game_stats_path, [])
        for stats in game_stats:
            if stats.get('player_name') == player_name:
                return stats
        return None

    def cache_game_state(self, session_id, state):
        cache = self._read_json(self.game_cache_path, {})
        cache[session_id] = {
            'state': state,
            'timestamp': datetime.utcnow().isoformat(),
            'expires_at': (datetime.utcnow().timestamp() + 7 * 24 * 60 * 60),
        }
        self._write_json(self.game_cache_path, cache)

    def get_cached_game_state(self, session_id):
        cache = self._read_json(self.game_cache_path, {})
        cached = cache.get(session_id)
        if not cached:
            return None

        expires_at = cached.get('expires_at', 0)
        if expires_at and float(expires_at) > datetime.utcnow().timestamp():
            return cached.get('state')
        return None

    def get_top_achievements(self, limit=10):
        leaderboard = self._read_json(self.leaderboard_path, [])
        top_scores = sorted(
            leaderboard,
            key=lambda score: int(score.get('achievements', 0)),
            reverse=True,
        )[:limit]
        return [{
            'name': item.get('name'),
            'emoji': item.get('emoji'),
            'achievements': item.get('achievements', 0),
        } for item in top_scores]

    def get_stats_summary(self):
        leaderboard = self._read_json(self.leaderboard_path, [])
        if not leaderboard:
            return None

        total_players = len(leaderboard)
        avg_cookies = sum(int(item.get('cookies', 0)) for item in leaderboard) / total_players
        avg_clicks = sum(int(item.get('clicks', 0)) for item in leaderboard) / total_players
        total_cookies = sum(int(item.get('cookies', 0)) for item in leaderboard)
        highest_cookies = max(int(item.get('cookies', 0)) for item in leaderboard)
        avg_play_time = sum(int(item.get('play_time', 0)) for item in leaderboard) / total_players

        return {
            'total_players': total_players,
            'avg_cookies': round(avg_cookies, 2),
            'avg_clicks': round(avg_clicks, 2),
            'total_cookies': total_cookies,
            'highest_cookies': highest_cookies,
            'avg_play_time': round(avg_play_time, 2),
        }

    def health_check(self):
        return True

    def create_user(self, username, password_hash, emoji='🎮'):
        users = self._read_json(self.users_path, [])
        for user in users:
            if user.get('username') == username:
                raise ValueError('Username already taken')

        user_id = uuid4().hex
        user = {
            '_id': user_id,
            'username': username,
            'password_hash': password_hash,
            'emoji': emoji,
            'created_at': datetime.utcnow().isoformat(),
        }
        users.append(user)
        self._write_json(self.users_path, users)
        logger.info('✅ User created: %s', username)
        return user_id

    def get_user(self, username):
        users = self._read_json(self.users_path, [])
        for user in users:
            if user.get('username') == username:
                return user
        return None

    def user_exists(self, username):
        return self.get_user(username) is not None

    def save_user_game_state(self, user_id, game_state):
        user_games = self._read_json(self.user_games_path, [])
        for index, entry in enumerate(user_games):
            if entry.get('user_id') == str(user_id):
                user_games[index] = {
                    'user_id': str(user_id),
                    'game_state': game_state,
                    'last_updated': datetime.utcnow().isoformat(),
                }
                break
        else:
            user_games.append({
                'user_id': str(user_id),
                'game_state': game_state,
                'last_updated': datetime.utcnow().isoformat(),
            })

        self._write_json(self.user_games_path, user_games)
        return True

    def load_user_game_state(self, user_id):
        user_games = self._read_json(self.user_games_path, [])
        for entry in user_games:
            if entry.get('user_id') == str(user_id):
                return entry.get('game_state')
        return None

    def authenticate_user(self, username, password):
        user = self.get_user(username)
        if not user:
            logger.warning('⚠️ Login attempt for non-existent user: %s', username)
            return None

        if verify_password(password, user.get('password_hash', '')):
            logger.info('✅ User authenticated: %s', username)
            return user

        logger.warning('⚠️ Failed login for user: %s', username)
        return None


db_manager = DatabaseManager()
