from __future__ import annotations
import asyncio
import threading
from enum import Enum
from typing import Optional, Dict, Any
from cachetools import TTLCache, LFUCache
from functools import lru_cache
import laba
from database import TelemetryLogger
from laba import CleanerRobot, RoomBounds, scenario_coverage, scenario_collision, room_width, room_height

from dataclasses import dataclass

@dataclass
class RobotStatus(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    ERROR = "error"
    STOPPED = "stopped"
    name: str
    sensors: dict[str, Any]
    actuators: dict[str, Any]
    mode: str | None = None
    last_error: str | None = None

class RobotService:
    def __init__(self):
        self.robot: Optional[CleanerRobot] = None
        self.status: RobotStatus = RobotStatus.IDLE
        self.current_scenario: Optional[str] = None
        self.error_message: Optional[str] = None
        self.variant_id: Optional[int] = None
        self.config: Dict[str, Any] = {}

        self.stop_event = threading.Event()
        self.scenario_thread: Optional[threading.Thread] = None

        # ---------- КЭШИРОВАНИЕ ----------
        self.sensor_cache = TTLCache(maxsize=50, ttl=1.0)  # сенсоры
        self.actuator_cache = LFUCache(maxsize=20)         # актуаторы
        self.position_cache_hits = 0
        self.position_cache_misses = 0
        self.db = TelemetryLogger()

    # ---------- ИНИЦИАЛИЗАЦИЯ ----------
    def initialize(self, variant_id: int, **params):
        rw = params.get("room_width")
        rh = params.get("room_height")
        step = params.get("step")
        brush_active = params.get("brush_active")

        if None in (rw, rh, step, brush_active):
            raise ValueError("Не указаны параметры робота")

        bounds = RoomBounds(0, rw, 0, rh)
        self.robot = CleanerRobot(bounds)
        self.robot.planner.step = step
        self.robot.brush.active = brush_active

        self.config = {"room_width": rw, "room_height": rh, "step": step, "brush_active": brush_active}
        self.variant_id = variant_id
        self.status = RobotStatus.IDLE
        self.stop_event.clear()
        self.invalidate_cache()

    # ---------- КЭШИРОВАНИЕ ----------
    @lru_cache(maxsize=128)
    def get_static_position(self):
        return self.robot.position if self.robot else (0, 0)

    def invalidate_cache(self):
        self.sensor_cache.clear()
        self.actuator_cache.clear()
        self.get_static_position.cache_clear()
        self.position_cache_hits = 0
        self.position_cache_misses = 0

    # ---------- СЦЕНАРИИ ----------
    async def run_scenario(self, scenario: str):
        if not self.robot:
            raise ValueError("Robot not initialized")
        if self.status == RobotStatus.RUNNING:
            raise ValueError("Scenario already running")

        self.status = RobotStatus.RUNNING
        self.current_scenario = scenario
        self.stop_requested = False
        self.error_message = None

        # передаём размеры комнаты в сценарии
        laba.room_width = self.config["room_width"]
        laba.room_height = self.config["room_height"]

        loop = asyncio.get_event_loop()

        try:
            if scenario == "A":
                func = laba.scenario_coverage
            elif scenario == "B":
                func = laba.scenario_collision
            else:
                if scenario not in self.SCENARIOS:
                    print(f"[ERROR] Scenario '{scenario}' not found")
                    return

            # запускаем сценарий в executor, передавая объект робота и флаг остановки
            await loop.run_in_executor(None, func)

            if self.stop_requested:
                self.status = RobotStatus.STOPPED
                print(f"Сценарий {scenario} остановлен пользователем")
            else:
                self.status = RobotStatus.IDLE
            self.current_scenario = None

        except Exception as e:
            self.status = RobotStatus.ERROR
            self.error_message = str(e)
            self.current_scenario = None
            raise

    def stop_scenario(self):
        if self.status != RobotStatus.RUNNING:
            print("No scenario running")
            return {"detail": "No scenario running"}

        self.stop_requested = True
        print("Запрос на остановку сценария отправлен")
        return {"detail": "Scenario stop requested"}

    # ---------- СТАТУС ----------
    def get_status(self):
        return {
            "status": self.status.value,
            "scenario": self.current_scenario or None,
            "error": self.error_message or None,
            "variant_id": self.variant_id
        }

    # ---------- СЕНСОРЫ ----------
    def get_sensor(self):
        if not self.robot:
            return {"position_x": 0, "position_y": 0, "bumper_triggered": 0}

        bounds = self.robot.room_bounds
        return {
            "position_x": self.robot.position[0],
            "position_y": self.robot.position[1],
            "bumper_triggered": int(self.robot.bumper.triggered),
            "direction": self.robot.planner.direction,
            "room_bounds": {"x_min": bounds.x_min, "x_max": bounds.x_max, "y_min": bounds.y_min, "y_max": bounds.y_max}
        }

    def get_sensor_state(self):
        if "sensors" in self.sensor_cache:
            self.position_cache_hits += 1
            return self.sensor_cache["sensors"]

        self.position_cache_misses += 1
        x, y = (0, 0) if not self.robot else self.robot.position
        data = {"position_x": x, "position_y": y, "bumper_triggered": int(self.robot.bumper.triggered if self.robot else 0)}
        self.sensor_cache["sensors"] = data
        return data

    # ---------- АКТУАТОРЫ ----------
    def get_actuator_state(self):
        if "act" in self.actuator_cache:
            return self.actuator_cache["act"]

        data = {"brush_active": self.robot.brush.active if self.robot else 0}
        self.actuator_cache["act"] = data
        return data

    # ---------- КОНФИГ ----------
    def update_config(self, **params):
        if not self.robot:
            raise ValueError("Robot not initialized")

        if "step" in params:
            self.robot.planner.step = params["step"]
            self.config["step"] = params["step"]

        if "brush_active" in params:
            self.robot.brush.active = params["brush_active"]
            self.config["brush_active"] = params["brush_active"]

        if "room_width" in params or "room_height" in params:
            rw = params.get("room_width", self.config["room_width"])
            rh = params.get("room_height", self.config["room_height"])
            self.robot.bounds = RoomBounds(0, rw, 0, rh)
            self.config["room_width"] = rw
            self.config["room_height"] = rh

        self.invalidate_cache()

    def get_config(self):
        return self.config

robot_service = RobotService()
