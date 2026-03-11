import sqlite3
from datetime import datetime
from typing import Optional, Dict, Any
import time
from functools import lru_cache
from cachetools import TTLCache, cached

# --- Настройки кэша ---
# --- Кэш на 50 элементов с временем жизни 10 секунд ---
sensor_cache = TTLCache(maxsize=50, ttl=10)
cache_hits = 0
cache_misses = 0

def cache_key(_, session_id, sensor_type):
    """Формирование ключа для кэша (без self)."""
    return (session_id, sensor_type)

class TelemetryLogger:
    """Логирование телеметрии робота в SQLite."""

    def __init__(self, db_path="robot_telemetry.db"):
        self.db_path = db_path
        self.conn = None
        self.session_id = None
        self.data = {}

    def connect(self):
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self.conn.row_factory = sqlite3.Row

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None

    def init_schema(self):
        cur = self.conn.cursor()
        cur.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                variant_id INTEGER NOT NULL,
                started_at TEXT NOT NULL,
                ended_at TEXT,
                status TEXT NOT NULL CHECK(status IN ('running','completed','error'))
            );
            CREATE TABLE IF NOT EXISTS sensor_readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                sensor_type TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                value REAL NOT NULL,
                unit TEXT
            );
            CREATE TABLE IF NOT EXISTS actuator_commands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                actuator_type TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                command REAL NOT NULL,
                status TEXT
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                timestamp TEXT NOT NULL,
                event_type TEXT NOT NULL,
                severity TEXT NOT NULL CHECK(severity IN ('info','warning','error')),
                message TEXT NOT NULL
            );
        """)
        self.conn.commit()
        cur.close()

    def start_session(self, variant_id=12, session_id=None):
        self.connect()
        ts = datetime.now().isoformat(timespec="seconds")
        if session_id is None:
            cur = self.conn.execute(
                "INSERT INTO sessions(variant_id, started_at, status) VALUES (?,?,?)",
                (variant_id, ts, "running")
            )
            self.conn.commit()
            session_id = cur.lastrowid
        self.session_id = session_id
        return session_id

    def create_session(self, variant_id: int) -> int:
        """Создать новую сессию и вернуть её ID."""
        assert self.conn is not None
        ts = datetime.utcnow().isoformat()
        cur = self.conn.execute(
            "INSERT INTO sessions(variant_id, started_at, status) VALUES"
            "(?, ?, ?)",
            (variant_id, ts, "running"),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_session(self, session_id: int) -> Optional[Dict[str, Any]]:
        """Получить детали сессии."""
        assert self.conn is not None
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM sessions WHERE id=?", (session_id,))
        row = cur.fetchone()
        if not row:
            return None
        keys = ["id", "variant_id", "started_at", "ended_at", "status"]
        return dict(zip(keys, row))

    def list_sessions(self, limit: int = 100) -> list[Dict[str, Any]]:
        """Список сессий."""
        cur = self.conn.execute(
            "SELECT * FROM sessions ORDER BY started_at DESC LIMIT ?",
            (limit,)
        )
        return [dict(row) for row in cur.fetchall()]

    def end_session(self, session_id, status="completed"):
        ts = datetime.utcnow().isoformat()
        cur = self.conn.cursor()
        cur.execute(
            "UPDATE sessions SET ended_at=?, status=? WHERE id=?",
            (ts, status, session_id),
        )
        self.conn.commit()
        cur.close()

    def get_latest_session(self):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT id, variant_id, started_at, ended_at, status
            FROM sessions
            ORDER BY id DESC
            LIMIT 1
        """)
        row = cur.fetchone()
        if not row:
            return None

        return {
            "session_id": row[0],
            "variant_id": row[1],
            "started_at": row[2],
            "ended_at": row[3],
            "status": row[4]
        }

    def get_last_sensor_readings(self, session_id, limit=10):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT sensor_type, value, unit, timestamp
            FROM sensor_readings
            WHERE session_id = ?
            AND id IN (
                SELECT MAX(id)
                FROM sensor_readings
                WHERE session_id = ?
                GROUP BY sensor_type
            )
        """, (session_id, session_id))
        rows = cur.fetchall()
        return [
            {"sensor_type": r[0], "value": r[1], "unit": r[2], "timestamp": r[3]}
            for r in rows
        ]

    def get_last_actuator_commands(self, session_id, limit=10):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT actuator_type, command, status, timestamp
            FROM actuator_commands
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT ?
        """, (session_id, limit))
        rows = cur.fetchall()
        return [
            {"actuator_type": r[0], "command": r[1], "status": r[2], "timestamp": r[3]}
            for r in rows
        ]

    def log_sensor(self, session_id, sensor_type, value, unit=""):
        assert self.conn is not None
        ts = datetime.utcnow().isoformat()
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO sensor_readings(session_id, sensor_type, value, unit, timestamp) VALUES (?,?,?,?,?)",
            (session_id, sensor_type, value, unit, ts),  # session_id передаётся аргументом
        )
        self.conn.commit()
        cur.close()

    def log_command(self, session_id, actuator_type, command, status="sent"): #actuator
        assert self.conn is not None
        ts = datetime.utcnow().isoformat()
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO actuator_commands(session_id, actuator_type, timestamp, command, status) VALUES (?,?,?,?,?)",
            (session_id, actuator_type, ts, command, status),
        )
        self.conn.commit()
        cur.close()

    def log_event(self, session_id, event_type, severity, message):
        ts = datetime.utcnow().isoformat()
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO events(session_id, timestamp, event_type, severity, message) VALUES (?,?,?,?,?)",
            (session_id, ts, event_type, severity, message),
        )
        self.conn.commit()
        cur.close()

    def sensor_stats(self, session_id: int, sensor_type: str):
        assert self.conn is not None
        cur = self.conn.execute(
            "SELECT COUNT(*) AS count, AVG(value) AS avg, MIN(value) AS min, MAX(value) AS max "
            "FROM sensor_readings WHERE session_id=? AND sensor_type=? COLLATE NOCASE",
            (session_id, sensor_type)
        )
        row = cur.fetchone()
        if not row or row[0] == 0:
            return None
        return {
            "count": row[0],
            "avg": row[1],
            "min": row[2],
            "max": row[3]
        }

    def list_events(self, session_id: int, severity: Optional[str] = None):
        if severity:
            cur = self.conn.execute(
                "SELECT * FROM events WHERE session_id=? AND severity=? ORDER BY timestamp",
                (session_id, severity))
        else:
            cur = self.conn.execute(
                "SELECT * FROM events WHERE session_id=? ORDER BY timestamp", (session_id,))
        return [dict(row) for row in cur.fetchall()]

    def save_sensor(self, session_id: int, sensor_type: str, value):
        """Медленная запись в БД (симуляция)."""
        time.sleep(0.1)
        key = (session_id, sensor_type)
        self.data[key] = value
        print(f"[БД] Данные сохранены: {key} = {value}")

    @cached(sensor_cache, key=cache_key)
    def get_sensor(self, session_id: int, sensor_type: str):
        """Медленное чтение данных (с кэшированием)."""
        global cache_misses
        cache_misses += 1
        key = (session_id, sensor_type)
        print(f"[БД] Чтение из базы (CACHE MISS): {key}")
        time.sleep(0.45)
        return self.data.get(key, None)

    def get_sensor_cached(self, session_id: int, sensor_type: str):
        """Чтение с ручным подсчетом попаданий (hit/miss)."""
        global cache_hits, cache_misses
        key = (session_id, sensor_type)
        if key in sensor_cache:
            cache_hits += 1
            print(f"[КЭШ] HIT: {key}")
            return [key]
        else:
            value = self.get_sensor(session_id, sensor_type)
            sensor_cache[key] = value
            print(f"[КЭШ] MISS: {key}")
            return value

    @lru_cache(maxsize=8)
    def get_statistics(self, sensor_type: str):
        """Пример расчёта статистики с кэшированием."""
        print(f"[БД] Пересчёт статистики для сенсора: {sensor_type}")
        time.sleep(0.6)
        values = [v for (sid, st), v in self.data.items() if st == sensor_type]
        if not values:
            return {"среднее": None, "мин": None, "макс": None}
        return {
            "среднее": sum(values) / len(values),
            "мин": min(values),
            "макс": max(values)
        }

    def get_cache_info(self):
        """Печать состояния кэша и метрик."""
        total = sensor_cache.currsize
        keys = list(sensor_cache.keys())
        total_access = cache_hits + cache_misses
        hit_rate = (cache_hits / total_access * 100) if total_access else 0
        return {
            "размер_кэша": total,
            "ключи_в_кэше": keys,
            "попадания (HIT)": cache_hits, # происходит, когда запрашиваемые данные уже находятся в кэше
            "промахи (MISS)": cache_misses, #запросы, которые не найдены в кэше и должны быть извлечены из исходного сервера
            "доля попаданий (%)": round(hit_rate, 2)  #процент запросов, которые обслуживаются напрямую из кэша
        }

db = TelemetryLogger()

# python -m uvicorn "main:app" --reload