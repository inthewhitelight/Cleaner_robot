import time
from database import TelemetryLogger

def benchmark():
    db = TelemetryLogger()
    session_id = 1

    # --- Сохраняем несколько сенсоров ---
    db.save_sensor(session_id, "position_x", 2.5)
    db.save_sensor(session_id, "position_y", 4.0)
    db.save_sensor(session_id, "bumper_triggered", 0.0)

    print("\n=== Первое чтение (CACHE MISS) ===")
    t0 = time.time()
    db.get_sensor_cached(session_id, "position_x")
    db.get_sensor_cached(session_id, "position_y")
    db.get_sensor_cached(session_id, "bumper_triggered")
    t1 = time.time()
    print(f"Время: {t1 - t0:.3f} с")

    print("\n=== Повторные чтения (CACHE HIT) ===")
    for i in range(3):
        tA = time.time()
        db.get_sensor_cached(session_id, "position_x")
        db.get_sensor_cached(session_id, "position_y")
        db.get_sensor_cached(session_id, "bumper_triggered")
        tB = time.time()
        print(f"Повтор {i + 1}: {tB - tA:.6f} с")

    print("\n=== Состояние кэша ===")
    print(db.get_cache_info())

if __name__ == "__main__":
    benchmark()