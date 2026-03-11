import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.filters import Command
from aiogram.types import Message
import os

from settings import load_settings
from robot_service_cached import robot_service  # импорт готового объекта

# ФОРМАТИРОВАНИЕ СТАТУСА
def format_status_text(
    status: dict,
    sensors: dict,
    actuators: dict,
) -> str:
    lines = []

    lines.append(f"Status: {status['status']}")
    lines.append(f"Scenario: {status['scenario']}")
    lines.append(f"Variant ID: {status['variant_id']}")

    if status.get("error"):
        lines.append(f"Error: {status['error']}")

    lines.append("\nSensors:")
    for k, v in sensors.items():
        lines.append(f"- {k}: {v}")

    lines.append("\n⚙Actuators:")
    for k, v in actuators.items():
        lines.append(f"- {k}: {v}")

    return "\n".join(lines)

# БОТ
async def main() -> None:
    logging.basicConfig(level=logging.INFO)

    settings = load_settings()
    bot = Bot(token=settings.bot_token)
    dp = Dispatcher()

    service = robot_service  # используем твою обёртку

    # ДОСТУП
    def is_allowed(user_id: int) -> bool:
        return (not settings.allowed_user_ids) or (user_id in settings.allowed_user_ids)

    @dp.message(Command("init"))
    async def init_cmd(m: Message):
        try:
            # пример значений для инициализации
            service.initialize(
                variant_id=12,
                room_width=5,
                room_height=5,
                step=1,
                brush_active=True
            )
            await m.answer("Робот инициализирован")
        except Exception as e:
            logging.exception("init failed")
            await m.answer(f"Ошибка инициализации: {e}")

    # /start
    @dp.message(Command("start"))
    async def start_cmd(m: Message):
        if m.from_user and not is_allowed(m.from_user.id):
            return await m.answer("Access denied")

        await m.answer(
            "Бот управления роботом\n\n"
            "Команды:\n"
            "/status — состояние\n"
            "/run_a — сценарий A\n"
            "/run_b — сценарий B\n"
            "/stop — остановить сценарий\n"
            "/config — текущая конфигурация\n"
            "/set <param> <value> — изменить параметр"
        )

    # /status
    @dp.message(Command("status"))
    async def status_cmd(m: Message):
        try:
            status = service.get_status()
            sensors = service.get_sensor_state()
            actuators = service.get_actuator_state()
            await m.answer(format_status_text(status, sensors, actuators))
        except Exception as e:
            logging.exception("status failed")
            await m.answer(f"Ошибка получения статуса: {e}")

    # /run_a
    @dp.message(Command("run_a"))
    async def run_a_cmd(m: Message):
        if service.robot is None:  # проверяем инициализацию
            return await m.answer("Робот не инициализирован. Используй /init")
        try:
            await service.run_scenario("A")
            await m.answer("Сценарий A запущен")
        except Exception as e:
            logging.exception("run_a failed")
            await m.answer(f"Ошибка сценария A: {e}")

    # /run_b
    @dp.message(Command("run_b"))
    async def run_b_cmd(m: Message):
        if service.robot is None:  # проверяем инициализацию
            return await m.answer("Робот не инициализирован. Используй /init")
        try:
            await service.run_scenario("B")
            await m.answer("Сценарий B запущен")
        except Exception as e:
            logging.exception("run_b failed")
            await m.answer(f"Ошибка сценария B: {e}")

    # /stop
    @dp.message(Command("stop"))
    async def stop_cmd(m: Message):
        result = service.stop_scenario()
        await m.answer(result["detail"])

    # /config
    @dp.message(Command("config"))
    async def config_cmd(m: Message):
        cfg = service.get_config()
        text = "\n".join(f"{k}: {v}" for k, v in cfg.items())
        await m.answer(f"Конфигурация:\n{text}")

    # /set
    @dp.message(Command("set"))
    async def set_cmd(m: Message):
        if not m.text:
            return

        parts = m.text.split(maxsplit=2)
        if len(parts) < 3:
            return await m.answer("Формат: /set <param> <value>")

        _, param, value = parts

        try:
            # приведение типов
            if value.isdigit():
                value = int(value)
            elif value.lower() in ("true", "false"):
                value = value.lower() == "true"

            service.update_config(**{param: value})
            await m.answer(f"{param} обновлён")
        except Exception as e:
            logging.exception("set failed")
            await m.answer(f"Ошибка set: {e}")

    @dp.message(Command("restart"))
    async def restart_cmd(m: Message):
        if m.from_user.id not in settings.allowed_user_ids:
            return await m.answer("Access denied")
        await m.answer("Перезагрузка бота...")
        os.execv(sys.executable, ["python"] + sys.argv)

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
