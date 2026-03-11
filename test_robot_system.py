import unittest
from unittest.mock import patch
from laba import CleanerRobot, RoomBounds

class TestRobotSystemIntegration(unittest.TestCase):
    """
    Интеграционные тесты для системы CleanerRobot.
    Проверяем взаимодействие компонентов: CoveragePlanner, Bumper, движение робота.
    """

    def setUp(self):
        # Создаём комнату и препятствия
        self.room = RoomBounds(0, 2, 0, 2)
        self.obstacles = [(1, 1)]
        self.robot = CleanerRobot(room_bounds=self.room, obstacles=self.obstacles)

    @patch("builtins.print")
    def test_coverage_planner_completes(self, mock_print):
        """CoveragePlanner проходит всю область без выхода за границы."""
        visited = set()
        planner = self.robot.planner
        while not planner.finished:
            next_cell = planner.get_next_cell()
            if next_cell is None:
                break
            visited.add(next_cell)
            # Симулируем перемещение робота
            self.robot.position = next_cell
            # Проверяем, что ячейка в пределах комнаты
            self.assertTrue(self.room.contains(*next_cell))
        # Проверим, что первая и последняя ячейки покрыты
        self.assertIn((self.room.x_min, self.room.y_min), visited)
        self.assertTrue(any(y == self.room.y_max for _, y in visited))

    @patch("builtins.print")
    def test_robot_avoids_obstacles(self, mock_print):
        """Робот выявляет препятствия и меняет направление."""
        obstacle_hit = False
        steps = 0
        max_steps = 50  # увеличить, чтобы точно попасть в препятствие

        while not self.robot.planner.finished and steps < max_steps:
            prev_direction = self.robot.planner.direction
            self.robot.move()
            if self.robot.bumper.triggered:
                obstacle_hit = True
                # После столкновения направление должно измениться
                new_direction = self.robot.planner.direction
                self.assertNotEqual(prev_direction, new_direction,
                                    msg=f"Направление не изменилось после столкновения на шаге {steps}")
                break
            steps += 1

        self.assertTrue(obstacle_hit, "Робот не столкнулся с препятствием за 50 шагов")

    @patch("builtins.print")
    def test_robot_starts_at_room_min(self, mock_print):
        """Тест: робот стартует в минимальной позиции комнаты."""
        self.assertEqual(self.robot.position, (self.room.x_min, self.room.y_min))

    @patch("builtins.print")
    def test_robot_resets_planner(self, mock_print):
        """Тест: сброс CoveragePlanner возвращает робота в начальное состояние."""
        planner = self.robot.planner
        # Проходим все ячейки через get_next_cell()
        while not planner.finished:
            next_cell = planner.get_next_cell()
            if next_cell is not None:
                self.robot.position = next_cell
        # После полного прохождения сбрасываем planner
        planner.reset()
        # Проверяем начальное состояние
        self.assertEqual(planner.current_x, self.room.x_min)
        self.assertEqual(planner.current_y, self.room.y_min)
        self.assertEqual(planner.direction, 'right')
        self.assertFalse(planner.finished)


if __name__ == '__main__':
    unittest.main()
