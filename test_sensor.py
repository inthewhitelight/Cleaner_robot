import unittest
from laba import Bumper

class TestBumperSensor(unittest.TestCase):
    """
    Тесты для сенсора столкновений Bumper.
    Тестируемый класс: Bumper
    Предметная область: определяет столкновение робота с препятствием.
    """
    def setUp(self):
        """Создание сенсора перед каждым тестом."""
        self.sensor = Bumper()

    def tearDown(self):
        """Очистка после теста."""
        self.sensor = None

    # --- Инициализация ---
    def test_initialization_with_valid_parameters(self):
        """Сенсор корректно инициализируется."""
        self.assertIsNotNone(self.sensor)
        self.assertFalse(self.sensor.triggered)
        self.assertIsNone(self.sensor.collision_point)

    # --- Метод detect_collision ---
    def test_collision_detection_true(self):
        """Проверяем, что при столкновении сенсор срабатывает."""
        robot_x, robot_y = 5.0, 5.0
        obstacles = [(5.2, 5.1)]  # достаточно близко → столкновение

        result = self.sensor.detect_collision(robot_x, robot_y, obstacles)

        self.assertTrue(result)
        self.assertTrue(self.sensor.triggered)
        self.assertEqual(self.sensor.collision_point, obstacles[0])

    def test_collision_detection_false(self):
        """Проверяем, что если столкновения нет, сенсор не срабатывает."""
        robot_x, robot_y = 1.0, 1.0
        obstacles = [(10, 10)]

        result = self.sensor.detect_collision(robot_x, robot_y, obstacles)

        self.assertFalse(result)
        self.assertFalse(self.sensor.triggered)
        self.assertIsNone(self.sensor.collision_point)

    def test_multiple_obstacles(self):
        """Проверяем, что сенсор срабатывает при столкновении с любым объектом."""
        robot_x, robot_y = 2.0, 2.0
        obstacles = [(10, 10), (2.2, 2.3), (20, 20)]

        result = self.sensor.detect_collision(robot_x, robot_y, obstacles)

        self.assertTrue(result)
        self.assertTrue(self.sensor.triggered)
        self.assertEqual(self.sensor.collision_point, (2.2, 2.3))

    # --- Диапазон значений ---
    def test_collision_threshold(self):
        """Проверяем граничные условия (0.5 по оси)."""
        robot_x, robot_y = 0.0, 0.0
        obstacles = [(0.49, 0.49)]

        result = self.sensor.detect_collision(robot_x, robot_y, obstacles)

        self.assertTrue(result)
        self.assertTrue(self.sensor.triggered)

    # --- Обработка невалидных параметров ---
    def test_invalid_parameters(self):
        """Неверные типы параметров должны приводить к ошибке."""

        # Неверный тип координаты X
        with self.assertRaises((TypeError, ValueError)):
            self.sensor.detect_collision("x", 1.0, [(1, 1)])

        # Неверный тип координаты Y
        with self.assertRaises((TypeError, ValueError)):
            self.sensor.detect_collision(1.0, None, [(1, 1)])

        # obstacles — строка → должна вызвать ошибку
        with self.assertRaises((TypeError, ValueError)):
            self.sensor.detect_collision(1.0, 1.0, "not_a_list")

        # Ломанный tuple в obstacles
        with self.assertRaises((TypeError, ValueError)):
            self.sensor.detect_collision(1.0, 1.0, [(1,)])

        # Некорректный элемент списка
        with self.assertRaises((TypeError, ValueError)):
            self.sensor.detect_collision(1.0, 1.0, [123])

if __name__ == '__main__':
    unittest.main()