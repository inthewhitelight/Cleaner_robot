from dataclasses import dataclass
from typing import List, Optional
from ultralytics import YOLO
import numpy as np
import cv2

# 1. Структура обнаруженного объекта
@dataclass
class DetectedObject:
    class_name: str
    confidence: float
    center_x: float
    center_y: float
    area: float

# 2. Сенсор YOLO
class VisionSensor:
    """Сенсор машинного зрения на основе YOLO."""
    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        confidence: float = 0.5,
        classes: Optional[List[str]] = None
    ):
        self.model = YOLO(model_path)
        self.confidence = confidence
        self.classes = classes  # None = все классы

    def read(self, frame: np.ndarray) -> List[DetectedObject]:
        results = self.model(frame, verbose=False)
        objects = []

        for result in results:
            for box in result.boxes:
                conf = float(box.conf[0])
                if conf < self.confidence:
                    continue

                cls_id = int(box.cls[0])
                name = self.model.names[cls_id]

                # фильтрация
                if self.classes and name not in self.classes:
                    continue

                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()

                objects.append(DetectedObject(
                    class_name=name,
                    confidence=conf,
                    center_x=(x1 + x2) / 2,
                    center_y=(y1 + y2) / 2,
                    area=(x2 - x1) * (y2 - y1)
                ))

        return objects

# 3. Контроллер для робота
from enum import Enum

class Action(Enum):
    STOP = "stop"
    AVOID_LEFT = "avoid left"
    AVOID_RIGHT = "avoid right"
    MOVE_FORWARD = "move forward"
    SEARCH = "search"

class SimpleVisionController:
    """Логика поведения робота-пылесоса на основе зрения."""
    def __init__(self, danger_area: float = 20000):
        self.danger_area = danger_area  # насколько большой объект считать опасно близким

    def decide(self, objects: List[DetectedObject], frame_width: int) -> tuple[Action, str]:

        if not objects:
            return Action.SEARCH, "No objects detected"

        # Ближайший объект — с наибольшей площадью
        closest = max(objects, key=lambda o: o.area)

        # Если близко → стоп
        if closest.area > self.danger_area:
            return Action.STOP, f"{closest.class_name} too close!"

        # Определяем позицию
        third = frame_width / 3
        x = closest.center_x

        if x < third:
            return Action.AVOID_LEFT, f"{closest.class_name} left → avoid"
        elif x > 2 * third:
            return Action.AVOID_RIGHT, f"{closest.class_name} right → avoid"
        else:
            return Action.MOVE_FORWARD, f"{closest.class_name} ahead"

# 4. ДЕМО
def demo():
    # Загружаем локальный файл
    image_path = r"C:\Users\auror\PycharmProjects\Cleaner_robot\кот.jpg"
    frame = cv2.imread(image_path)

    if frame is None:
        print("Ошибка: изображение не найдено!")
        print(image_path)
        return

    # Сенсор: ищем только нужные объекты
    sensor = VisionSensor(
        confidence=0,
        classes=["cat", "chair", "tv", "cabinet", "wardrobe", "dining table"]
    )

    objects = sensor.read(frame)
    print("\n=== Обнаруженные объекты ===")
    for obj in objects:
        print(f"{obj.class_name}: {obj.confidence:.0%}, area={obj.area:.0f}, center=({obj.center_x:.0f},{obj.center_y:.0f})")

    # Контроллер
    controller = SimpleVisionController(danger_area=500000)
    action, reason = controller.decide(objects, frame_width=frame.shape[1])

    print("\n=== Решение контроллера ===")
    print(f"Action: {action.value}")
    print(f"Reason: {reason}")

    # Визуализация
    for obj in objects:
        cx, cy = int(obj.center_x), int(obj.center_y)

        cv2.circle(frame, (cx, cy), 10, (0, 255, 0), -1)
        label = f"{obj.class_name} {obj.confidence:.0%}"

        cv2.putText(frame, label, (cx - 50, cy - 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

    cv2.putText(frame, f"Action: {action.value}",
                (10, 30), cv2.FONT_HERSHEY_SIMPLEX,
                1, (0, 0, 255), 2)

    frame_small = cv2.resize(frame, (900, 700))

    # frame_small = cv2.cvtColor(frame_small, cv2.COLOR_BGR2GRAY)  # изменение цвета на чб
    # frame_small = cv2.Canny(frame_small, 10, 10)

    cv2.imshow("Vision Demo", frame_small)
    cv2.waitKey(0)
    cv2.destroyAllWindows()

if __name__ == "__main__":
    demo()
