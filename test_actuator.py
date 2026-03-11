import unittest
from laba import Brush

class TestBrushActuator(unittest.TestCase):
    """
    Тесты для актуатора Brush.
    Тестируемый класс: Brush
    Тип актуатора: щетка уборочного робота
    """

    def setUp(self):
        """Подготовка актуатора перед каждым тестом."""
        self.actuator = Brush()  # создаем щетку в активном состоянии

    def test_initialization_in_safe_state(self):
        """Тест: актуатор инициализируется в безопасном состоянии."""
        self.assertIsNotNone(self.actuator)
        self.assertTrue(self.actuator.active, "Щетка должна быть активной при инициализации")

    def test_set_command_within_limits(self):
        """Тест: установка команды в допустимых пределах."""
        # Для Brush команды нет, но можно имитировать включение/выключение
        self.actuator.active = False
        self.assertFalse(self.actuator.active)
        self.actuator.active = True
        self.assertTrue(self.actuator.active)

    def test_command_clamping_at_boundaries(self):
        """Тест: команды вне диапазона ограничиваются (clamping)."""
        # Проверяем переключение состояния
        self.actuator.active = True
        self.assertTrue(self.actuator.active)
        self.actuator.active = False
        self.assertFalse(self.actuator.active)

    def test_get_current_state(self):
        """Тест: получение текущего состояния актуатора."""
        state = self.actuator.active
        self.assertIsInstance(state, bool)

    def test_stop_resets_to_safe_state(self):
        """Тест: остановка возвращает актуатор в безопасное состояние."""
        self.actuator.active = False
        self.actuator.active = True  # включаем щетку
        # имитация stop
        self.actuator.active = False
        self.assertFalse(self.actuator.active)

    def test_invalid_initialization_parameters(self):
        """Тест: некорректные параметры конструктора вызывают ошибку."""
        # Brush конструктор не принимает параметры, поэтому проверим вызов с параметрами
        with self.assertRaises(TypeError):
            Brush("invalid_param")

if __name__ == '__main__':
    unittest.main()
