from typing import List, Tuple, Set
import time

class DiscreteCoveragePlanner:
    """
    Планировщик движения 'змейкой', старт в верхнем левом углу.
    Координаты целые; шаг = 1.
    room_bounds: (x_min, x_max, y_min, y_max)
    """
    def __init__(self, room_bounds, step: int = 1):
        self.room_bounds = room_bounds
        self.step = step
        # start at top-left: x_min, y_max
        self.current_x = room_bounds.x_min
        self.current_y = room_bounds.y_max
        self.direction = 'right'  # 'right' or 'left'
        self.finished = False

    def get_next_cell(self):
        if self.finished:
            return None

        x = self.current_x
        y = self.current_y

        # compute next position for internal pointer
        if self.direction == 'right':
            next_x = x + self.step
            if next_x > self.room_bounds.x_max:
                # move down one row (y decreases)
                next_y = y - self.step
                if next_y < self.room_bounds.y_min:
                    self.finished = True
                    return None
                self.current_x = self.room_bounds.x_max  # next row starts from right (snake)
                self.current_y = next_y
                self.direction = 'left'
            else:
                self.current_x = next_x
        else:  # left
            next_x = x - self.step
            if next_x < self.room_bounds.x_min:
                next_y = y - self.step
                if next_y < self.room_bounds.y_min:
                    self.finished = True
                    return None
                self.current_x = self.room_bounds.x_min
                self.current_y = next_y
                self.direction = 'right'
            else:
                self.current_x = next_x

        return (x, y)


class DiscreteSimulator:
    """
    Дискретный симулятор, который использует CleanerRobot экземпляр из laba.py
    и управляет им по клеткам. Он НЕ меняет внутр. Planner робота, а управляет
    позицией robot.position напрямую.
    obstacles: list of (x,y) integer coordinates — те клетки, которые заняты.
    """
    def __init__(self, robot, room_bounds, obstacles: List[Tuple[int, int]] = None, step: int = 1):
        self.robot = robot
        self.room_bounds = room_bounds
        self.obstacles = set(obstacles or [])
        self.planner = DiscreteCoveragePlanner(room_bounds, step=step)
        self.deferred = []  # пропущенные клетки, которые нужно добрать в конце
        self.time = 0.0
        self.step_time = 0.05  # сек на шаг, для визуализации

        # force robot to start at top-left (without modifying laba source permanently)
        start = (room_bounds.x_min, room_bounds.y_max)
        self.robot.position = start
        # ensure robot.planner internal state doesn't interfere (we won't call it)
        # but keep it for compatibility
        if hasattr(self.robot, "planner"):
            self.robot.planner.current_x = room_bounds.x_min
            self.robot.planner.current_y = room_bounds.y_min

    def is_obstacle(self, coord):
        return coord in self.obstacles

    def run_once(self):
        """Один шаг симуляции — взять следующую клетку и попытаться туда перейти."""
        next_cell = self.planner.get_next_cell()
        if next_cell is None:
            return False  # finished

        x, y = next_cell

        # Если целевая клетка — препятствие, пытаемся обход
        if self.is_obstacle((x, y)):
            # попытка 1: вниз (т.к. старт сверху, "вниз" = y-1)
            down = (x, y - 1)
            right = (x + 1, y)
            moved = False

            if self._in_bounds(down) and not self.is_obstacle(down):
                # отойти вниз и пометить пропущенную ячейку (x,y) в deferred
                self.deferred.append((x, y))
                self.robot.position = down
                moved = True
            elif self._in_bounds(right) and not self.is_obstacle(right):
                # отойти вправо и пометить (x,y) в deferred
                self.deferred.append((x, y))
                self.robot.position = right
                moved = True
            else:
                # не можем обойти, помечаем и продолжаем (чтобы не зациклиться)
                # пометим как невозможный и просто продолжим (не двигаем робота)
                # возвращаем True чтобы симуляция продолжилась
                # добавляем (x,y) в deferred, но помечать как blocked
                self.deferred.append((x, y))
                moved = True  # считаем шаг выполненным, чтобы не зависнуть

            # обновление bumper
            self.robot.bumper.detect_collision(self.robot.position[0], self.robot.position[1], list(self.obstacles))
            time.sleep(self.step_time)
            self.time += self.step_time
            return True

        # иначе — свободная клетка, переходим в неё
        self.robot.position = (x, y)
        # обновляем bumper (в нашем варианте обычно False)
        self.robot.bumper.detect_collision(self.robot.position[0], self.robot.position[1], list(self.obstacles))

        time.sleep(self.step_time)
        self.time += self.step_time
        return True

    def _in_bounds(self, coord):
        x, y = coord
        return (self.room_bounds.x_min <= x <= self.room_bounds.x_max and
                self.room_bounds.y_min <= y <= self.room_bounds.y_max)

    def run_full(self, callback=None, max_steps=10000):
        """
        Запустить полную симуляцию:
        - основной проход змейкой
        - потом закрываем deferred клетки (если остались)
        callback(robot.position, bumper_triggered, time) вызывается после каждого шага (для визуализации)
        """
        steps = 0
        # основной проход
        while steps < max_steps:
            cont = self.run_once()
            if callback:
                callback(self.robot.position, self.robot.bumper.triggered, self.time)
            steps += 1
            if not cont:
                break

        # добираем отложенные клетки (если они свободны и не препятствие)
        for cell in list(self.deferred):
            if not self._in_bounds(cell):
                continue
            if self.is_obstacle(cell):
                continue
            # перемещаемся прямо в клетку (симулируем обход)
            self.robot.position = cell
            self.robot.bumper.detect_collision(self.robot.position[0], self.robot.position[1], list(self.obstacles))
            if callback:
                callback(self.robot.position, self.robot.bumper.triggered, self.time)
            steps += 1
            time.sleep(self.step_time)
            self.time += self.step_time

        return steps
