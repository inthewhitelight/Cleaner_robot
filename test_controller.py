import unittest
from laba import CoveragePlanner, RoomBounds

class TestCoveragePlanner(unittest.TestCase):
    """
    Тесты для контроллера CoveragePlanner.
    Алгоритм: планирование покрытия области по змейке (serpentine).
    """

    def setUp(self):
        """Создаем планировщик для маленькой комнаты 0-2 x 0-2."""
        bounds = RoomBounds(0, 2, 0, 2)
        self.planner = CoveragePlanner(bounds, step=1.0)

    def test_initialization_with_valid_parameters(self):
        """Проверка корректной инициализации."""
        self.assertEqual(self.planner.current_x, 0)
        self.assertEqual(self.planner.current_y, 0)
        self.assertEqual(self.planner.direction, 'right')
        self.assertFalse(self.planner.finished)

    def test_get_next_cell_type_and_value(self):
        """Метод get_next_cell возвращает координаты кортежем."""
        cell = self.planner.get_next_cell()
        self.assertIsInstance(cell, tuple)
        self.assertEqual(len(cell), 2)
        x, y = cell
        self.assertTrue(self.planner.room_bounds.contains(x, y))

    def test_algorithm_logic(self):
        """Проверка прохода всей области."""
        visited = set()
        while not self.planner.finished:
            cell = self.planner.get_next_cell()
            if cell is not None:
                visited.add(cell)
        # Добавляем последнюю позицию планировщика (верхний правый угол)
        visited.add((self.planner.current_x, self.planner.current_y))

        expected_cells = {(0, 0), (1, 0), (2, 0),
                          (0, 1), (1, 1), (2, 1),
                          (0, 2), (1, 2), (2, 2)}
        self.assertEqual(visited, expected_cells)

    def test_reset_functionality(self):
        """Проверка метода reset."""
        self.planner.get_next_cell()
        self.planner.reset()
        self.assertEqual(self.planner.current_x, self.planner.room_bounds.x_min)
        self.assertEqual(self.planner.current_y, self.planner.room_bounds.y_min)
        self.assertEqual(self.planner.direction, 'right')
        self.assertFalse(self.planner.finished)

    def test_boundary_cases(self):
        """Проверка поведения на границах комнаты."""
        # Пройти до конца
        while not self.planner.finished:
            self.planner.get_next_cell()
        # После завершения метод get_next_cell должен возвращать None
        self.assertIsNone(self.planner.get_next_cell())

if __name__ == '__main__':
    unittest.main()


# python -m coverage run -m unittest discover -s .venv -p "test_*.py"