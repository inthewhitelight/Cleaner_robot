import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.widgets import Button, Slider
from collections import deque

class Visualizer:
    """
    Лёгкий визуализатор для дискретной клеточной симуляции.
    Ожидает:
      - room_bounds с атрибутами x_min,x_max,y_min,y_max
      - obstacles: список объектов с .x и .y или список кортежей (x,y)
    """

    def __init__(self, room_bounds, obstacles=None, figsize=(6,6)):
        self.bounds = room_bounds
        self.obstacles = obstacles or []
        self.fig, self.ax = plt.subplots(figsize=figsize)

        self.ax.set_xlim(self.bounds.x_min, self.bounds.x_max + 1)
        self.ax.set_ylim(self.bounds.y_min, self.bounds.y_max + 1)
        self.ax.set_aspect("equal")
        self.ax.invert_yaxis()
        self.ax.grid(True, linestyle='--', alpha=0.4)

        # рамка комнаты
        rect = patches.Rectangle((self.bounds.x_min, self.bounds.y_min),
                                  self.bounds.x_max - self.bounds.x_min + 1,
                                  self.bounds.y_max - self.bounds.y_min + 1,
                                  linewidth=2, edgecolor='black', facecolor='none')
        self.ax.add_patch(rect)

        # препятствия
        for obs in self.obstacles:
            if hasattr(obs, 'x'):
                ox = obs.x; oy = obs.y
            else:
                ox, oy = obs
            square = patches.Rectangle((ox, oy), 1, 1, facecolor='red', edgecolor='darkred', alpha=0.8)
            self.ax.add_patch(square)

        # робот
        self.robot_patch = patches.Rectangle((0,0), 1, 1, facecolor='cyan', edgecolor='blue')
        self.ax.add_patch(self.robot_patch)

        # траектория
        self.traj_x = deque(maxlen=10000)
        self.traj_y = deque(maxlen=10000)
        self.traj_line, = self.ax.plot([], [], 'b--', alpha=0.6)

        # информационный текст
        self.info = self.ax.text(0.02, 0.98, "", transform=self.ax.transAxes,
                                 verticalalignment='top', fontsize=9,
                                 bbox=dict(facecolor='white', alpha=0.8))

        # кнопки
        ax_pause = plt.axes([0.7, 0.02, 0.12, 0.05])
        self.btn_pause = Button(ax_pause, "Pause")
        self.btn_pause.on_clicked(self._toggle_pause)

        ax_reset = plt.axes([0.84, 0.02, 0.12, 0.05])
        self.btn_reset = Button(ax_reset, "Reset")
        self.btn_reset.on_clicked(self._reset)

        # ползунок скорости
        ax_speed = plt.axes([0.02, 0.02, 0.4, 0.03])
        self.slider_speed = Slider(ax_speed, 'Speed', 0.1, 3.0, valinit=1.0)
        self.slider_speed.on_changed(self._update_speed)
        self.speed = 1.0  # текущий коэффициент скорости

        self.paused = False

    def _toggle_pause(self, _):
        self.paused = not self.paused
        self.btn_pause.label.set_text("Resume" if self.paused else "Pause")

    def _reset(self, _):
        self.traj_x.clear()
        self.traj_y.clear()

    def _update_speed(self, val):
        self.speed = val

    def update(self, pos, bumper, sim_time):
        if self.paused:
            return

        x, y = pos
        self.robot_patch.set_xy((x, y))

        # обновляем траекторию
        self.traj_x.append(x + 0.5)
        self.traj_y.append(y + 0.5)
        self.traj_line.set_data(list(self.traj_x), list(self.traj_y))

        # информация
        txt = f"Time: {sim_time:.2f}s\nPos: ({x},{y})\nBumper: {'HIT' if bumper else 'OK'}\nSpeed: {self.speed:.2f}x"
        self.info.set_text(txt)

        self.fig.canvas.draw_idle()
        plt.pause(0.001 / self.speed)  # скорость влияет на паузу между кадрами

    def show(self):
        plt.show()
