import random
import time
from database import TelemetryLogger
import requests

class RoomBounds:
    def __init__(self, x_min, x_max, y_min, y_max):
        self.x_min = x_min
        self.x_max = x_max
        self.y_min = y_min
        self.y_max = y_max

    def __repr__(self):
        return f"RoomBounds(x:[{self.x_min},{self.x_max}], y:[{self.y_min},{self.y_max}])"

    def contains(self, x, y):
        return self.x_min <= x <= self.x_max and self.y_min <= y <= self.y_max

class CoveragePlanner:
    def __init__(self, room_bounds, step=1.0):
        self.room_bounds = room_bounds
        self.step = step
        self.current_x = room_bounds.x_min
        self.current_y = room_bounds.y_min
        self.direction = 'right'  # or 'left'
        self.finished = False

    def __repr__(self):
        return (f"CoveragePlanner(pos=({self.current_x:.2f},{self.current_y:.2f}), "
                f"direction={self.direction})")

    def get_next_cell(self):
        # Возвращает следующую ячейку (координаты)
        if self.finished:
            return None

        # В зависимости от направления двигаемся по x
        x = self.current_x
        y = self.current_y

        # Обновляем позицию для следующего шага
        if self.direction == 'right':
            next_x = x + self.step
            if next_x > self.room_bounds.x_max:
                # переходим на следующую строку
                next_y = y + self.step
                if next_y > self.room_bounds.y_max:
                    self.finished = True
                    return None
                self.current_x = self.room_bounds.x_min
                self.current_y = next_y
            else:
                self.current_x = next_x
        else:  # direction == 'left'
            next_x = x - self.step
            if next_x < self.room_bounds.x_min:
                next_y = y + self.step
                if next_y > self.room_bounds.y_max:
                    self.finished = True
                    return None
                self.current_x = self.room_bounds.x_max
                self.current_y = next_y
            else:
                self.current_x = next_x

        return (x, y)

    def reset(self):
        self.current_x = self.room_bounds.x_min
        self.current_y = self.room_bounds.y_min
        self.finished = False
        self.direction = 'right'

class Bumper:
    def __init__(self):
        self.triggered = False
        self.collision_point = None

    def __repr__(self):
        return f"Bumper(triggered={self.triggered})"

    def detect_collision(self, robot_x, robot_y, obstacles):
        # obstacles — список (x,y)
        for ox, oy in obstacles:
            if abs(ox - robot_x) < 0.5 and abs(oy - robot_y) < 0.5:
                self.triggered = True
                self.collision_point = (ox, oy)
                return True
        self.triggered = False
        self.collision_point = None
        return False

class Brush:
    def __init__(self):
        self.active = True

    def __repr__(self):
        return f"Brush(active={self.active})"

    def clean(self):
        # Имитация процесса чистки
        pass

class CleanerRobot:
    def __init__(self, room_bounds, obstacles=None):
        self.position = (room_bounds.x_min, room_bounds.y_min)
        self.room_bounds = room_bounds
        self.planner = CoveragePlanner(room_bounds)
        self.bumper = Bumper()
        self.brush = Brush()
        self.obstacles = obstacles if obstacles else []

    def __repr__(self):
        return (f"CleanerRobot(pos=({self.position[0]:.2f},{self.position[1]:.2f}), "
                f"{self.planner}, {self.bumper}, {self.brush})")

    def move(self):
        next_cell = self.planner.get_next_cell()
        if next_cell is None:
            print("Область полностью покрыта.")
            return False

        x, y = next_cell

        # Проверка столкновений
        if self.bumper.detect_collision(x, y, self.obstacles):
            print(f"Столкновение на ({x:.2f}, {y:.2f}) с препятствием {self.bumper.collision_point}")
            # Меняем направление
            self.planner.direction = 'left' if self.planner.direction == 'right' else 'right'
            return True

        # Обновляем позицию и печатаем шаг
        self.position = (x, y)
        print(f"Робот переместился в ({x:.2f},{y:.2f})")
        return True

# response = requests.post("http://localhost:8000/sessions", json={"variant_id": 12})
# if response.status_code == 201:
#     session_id = response.json()["id"]
#     print(f"Сессия {session_id} успешно создана")
# else:
#     print("Ошибка при создании сессии:", response.status_code, response.text)
#     exit()

room_width = 5
room_height = 5

# --- Сценарии ---
def scenario_coverage():
    print("=== SCN-12A: Покрытие с телеметрией ===")
    room = RoomBounds(0, room_width, 0, room_height)
    robot = CleanerRobot(room)

    logger = TelemetryLogger()
    logger.connect()
    logger.init_schema()
    session_id = logger.start_session(variant_id=12)

    steps = 0
    try:
        while robot.move():
            x, y = robot.position

            # Локальное логирование
            logger.log_sensor(session_id, "position_x", x, "m")
            logger.log_sensor(session_id, "position_y", y, "m")

            # Через API
            requests.post(f"http://127.0.0.1:8000/sessions/{session_id}/sensors",
                          json={"sensor_type": "position_x", "value": x, "unit": "m"})
            requests.post(f"http://127.0.0.1:8000/sessions/{session_id}/sensors",
                          json={"sensor_type": "position_y", "value": y, "unit": "m"})

            # Очистка (щётка)
            logger.log_command(session_id, "brush", 1.0 if robot.brush.active else 0.0)

            steps += 1
            time.sleep(0.2)
            if steps > 100:
                break

        logger.end_session(session_id, "completed")
        requests.post(f"http://127.0.0.1:8000/sessions/{session_id}/end", json={"status": "completed"})
        print(f"Сценарий A завершён. Всего шагов: {steps}")

    except Exception as e:
        logger.log_event(session_id, "error", "error", str(e))
        logger.end_session(session_id, "error")

        # requests.post(f"http://127.0.0.1:8000/sessions/{session_id}/event", json={"status": "error"})
    finally:
        logger.close()

        print(f"Общее число шагов: {steps}")

def scenario_collision():
    print("\n=== SCN-12B: Столкновение и обход препятствий===")
    room = RoomBounds(0, room_width, 0, room_height)

    #Количество препятствий
    num_obstacles = random.randint(2, 4)

    #Генерация случайных целых координат препятствий
    obstacles = set()
    while len(obstacles) < num_obstacles:
        ox = random.randint(room.x_min + 1, room.x_max - 1)
        oy = random.randint(room.y_min + 1, room.y_max - 1)
        if (ox, oy) != (room.x_min, room.y_min):  # не ставим препятствие на старте
            obstacles.add((ox, oy))
    obstacles = list(obstacles)

    print(f"Препятствия установлены в точках: {obstacles}")

    robot = CleanerRobot(room, obstacles=obstacles)

    # --- Телеметрия ---
    logger = TelemetryLogger()
    logger.connect()
    logger.init_schema()
    session_id = logger.start_session(variant_id=12)

    steps = 0

    try:
        while True:
            x, y = robot.position
            bumper = 1 if robot.bumper.triggered else 0

            requests.post(f"http://127.0.0.1:8000/sessions/{session_id}/sensors",
                          json={"sensor_type": "position_x", "value": x, "unit": "m"})
            requests.post(f"http://127.0.0.1:8000/sessions/{session_id}/sensors",
                          json={"sensor_type": "position_y", "value": y, "unit": "m"})
            requests.post(f"http://127.0.0.1:8000/sessions/{session_id}/sensors",
                          json={"sensor_type": "bumper_triggered", "value": bumper, "unit": ""})

            # Проверка выхода за границы
            if not room.contains(x, y):
                print("Область полностью покрыта")
                break

            # Проверка столкновения с любым препятствием
            hit = robot.bumper.detect_collision(x, y, robot.obstacles)
            if hit:
                ox, oy = robot.bumper.collision_point
                print(f"Столкновение с препятствием в ({float(ox)}, {float(oy)})")

                # Логирование столкновения
                logger.log_sensor(session_id, "bumper_triggered", 1.0, "")
                logger.log_event(session_id, "collision", "warning", f"Столкновение с ({float(ox)},{float(oy)})")

                if bumper == 1:
                    requests.post(
                        f"http://127.0.0.1:8000/sessions/{session_id}/events",
                        json={
                            "event_type": "collision",
                            "severity": "warning",
                            "message": message
                        }
                    )

                # --- Алгоритм обхода препятствия ---
                if y + 1 <= room.y_max:  # обходит снизу
                    robot.position = (x, y + 1)
                    print(f"Обход препятствия: движение вниз в ({float(x)}, {float(y + 1)})")
                elif x + 1 <= room.x_max:  # если снизу нельзя, обходит справа
                    robot.position = (x + 1, y)
                    print(f"Обход препятствия: движение вправо в ({float(x + 1)}, {float(y)})")
                else:
                    print("Робот не может обойти препятствие.")
                    break

                time.sleep(0.2)
                continue
            else:
                logger.log_sensor(session_id, "bumper_triggered", 0.0, "")

            # --- Обычное движение вправо ---
                next_x = x + 1
                if next_x > room.x_max:
                    robot.position = (room.x_min, y + 1)
                else:
                    robot.position = (next_x, y)

            # --- Логирование положения и команд ---
                x, y = robot.position
                logger.log_sensor(session_id, "position_x", x, "m")
                logger.log_sensor(session_id, "position_y", y, "m")
                logger.log_command(session_id, "drive", 1.0)
                logger.log_command(session_id, "brush", 1.0 if robot.brush.active else 0.0)

                print(f"Робот переместился в ({float(x)}, {float(y)})")

            steps += 1
            time.sleep(0.2)
            if steps > 80:
                break

        requests.post(f"http://127.0.0.1:8000/sessions/{session_id}/end",
                      json={"status": "completed"})

        logger.end_session("completed")

    except Exception as e:
        logger.log_event(session_id, "runtime", "error", str(e))
        logger.end_session("error")

        requests.post(f"http://127.0.0.1:8000/sessions/{session_id}/events",
                      json={"event_type": "runtime", "severity": "error", "message": str(e)})
        requests.post(f"http://127.0.0.1:8000/sessions/{session_id}/end",
                      json={"status": "error"})
    finally:
        logger.close()

    print(f"Сценарий завершён, шагов: {steps}")

# Запуск сценариев
if __name__ == "__main__":
    response = requests.post("http://localhost:8000/sessions", json={"variant_id": 12})
    scenario_coverage()
    scenario_collision()