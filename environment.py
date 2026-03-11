from dataclasses import dataclass
from typing import List, Tuple
import numpy as np

@dataclass
class Obstacle:
    """Круглое препятствие."""
    x: float
    y: float
    radius: float

class Environment:
    """
    Окружение для робота-пылесоса в виде сетки.
    Робот движется по клеткам step = 1.
    """
    def __init__(self, width: int = 10, height: int = 10):
        self.width = width
        self.height = height
        self.obstacles: List[Obstacle] = []

        # Границы в виде RoomBounds
        # x = 0..width-1
        # y = 0..height-1
        self.bounds = (0, width - 1, 0, height - 1)

    # ОБЪЕКТЫ ОКРУЖЕНИЯ

    def add_obstacle(self, x: float, y: float, radius: float):
        """Добавить круглое препятствие."""
        self.obstacles.append(Obstacle(x, y, radius))

    # ПРОВЕРКИ

    def in_bounds(self, x: int, y: int) -> bool:
        """Проверка, что клетка внутри зоны."""
        x_min, x_max, y_min, y_max = self.bounds
        return x_min <= x <= x_max and y_min <= y <= y_max

    def is_obstacle(self, x: int, y: int) -> bool:
        """
        Проверка, что клетка занята препятствием.
        Препятствие считается занимающим клетку,
        если центр круга находится ближе радиуса к центру клетки.
        """
        for obs in self.obstacles:
            dx = x - obs.x
            dy = y - obs.y
            dist = np.sqrt(dx * dx + dy * dy)

            if dist <= obs.radius:
                return True

        return False

    def get_sensor_reading(self, robot_pos: Tuple[float, float],
                           robot_theta: float,
                           sensor_type: str = "range") -> float:
        """
        Простейший дальномер вперёд.
        Но для пылесоса не используется.
        """
        if sensor_type != "range":
            return 0.0

        max_range = 5.0
        rx, ry = robot_pos
        dx = np.cos(robot_theta)
        dy = np.sin(robot_theta)

        for dist in np.linspace(0, max_range, 50):
            px = rx + dx * dist
            py = ry + dy * dist

            # столкновение с кругами
            for obs in self.obstacles:
                if np.sqrt((px - obs.x) ** 2 + (py - obs.y) ** 2) < obs.radius:
                    return dist

        return max_range
