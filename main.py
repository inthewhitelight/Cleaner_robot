from fastapi import FastAPI, HTTPException, Query, Depends, BackgroundTasks
from typing import Optional
from fastapi.responses import JSONResponse

from models import (
    SessionCreate, SessionEnd, SessionResponse,
    SensorReading, ActuatorCommand, EventLog,
    SensorStatsResponse, EventResponse,
    RobotConfig, ConfigUpdate, ScenarioRequest,
    StatusResponse, SensorResponse, ActuatorResponse, ConfigResponse
)
from robot_service_cached import robot_service, RobotStatus
from database import db

import time
from laba import RoomBounds, CleanerRobot
from simulator import DiscreteSimulator
from visualizer import Visualizer
import random

app = FastAPI(
    title="Robot Control API",
    description="REST API для управления робототехнической системой",
    version="2.0.0"
)

# --- Lifecycle ---
def get_db():
    if db.conn is None:
        db.connect()
        db.init_schema()
    return db

# --- Health ---
@app.get("/health", tags=["Health"])
async def health():
    return {"status": "ok"}

# --- Sessions ---
@app.post("/sessions", response_model=SessionResponse, status_code=201, tags=["Sessions"])
async def create_session(payload: SessionCreate, database=Depends(get_db)):
    try:
        session_id = database.create_session(payload.variant_id)
        session = database.get_session(session_id)
        return session
    except Exception:
        import traceback
        detail = traceback.format_exc()
        raise HTTPException(status_code=500, detail=detail)

@app.get("/sessions", response_model=list[SessionResponse], tags=["Sessions"])
async def list_sessions(database=Depends(get_db), limit: int = Query(100, ge=1, le=1000)):
    return database.list_sessions(limit=limit)

@app.get("/sessions/{session_id}", response_model=SessionResponse, tags=["Sessions"])
async def get_session(session_id: int):
    session = db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    return session

@app.post("/sessions/{session_id}/end", response_model=SessionResponse, tags=["Sessions"])
async def end_session(session_id: int, payload: SessionEnd, database=Depends(get_db)):
    session = database.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    if session["status"] != "running":
        raise HTTPException(status_code=400, detail="Session already ended")
    database.end_session(session_id, payload.status)
    return database.get_session(session_id)

# --- Logging ---
@app.post("/sessions/{session_id}/sensors", status_code=201, tags=["Logging"])
async def log_sensor(session_id: int, payload: SensorReading, database=Depends(get_db)):
    session = database.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    database.log_sensor(session_id, payload.sensor_type, payload.value, payload.unit)
    return {"message": "Sensor reading logged"}

@app.post("/sessions/{session_id}/actuators", status_code=201, tags=["Logging"])
async def log_actuator(session_id: int, payload: ActuatorCommand, database=Depends(get_db)):
    session = database.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    database.log_command(session_id, payload.actuator_type, payload.command, payload.status)
    return {"message": "Actuator command logged"}

@app.post("/sessions/{session_id}/events", status_code=201, tags=["Logging"])
async def log_event(session_id: int, payload: EventLog, database=Depends(get_db)):
    session = database.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    database.log_event(session_id, payload.event_type, payload.severity, payload.message)
    return {"message": "Event logged"}

# --- Analytics ---
@app.get("/sessions/{session_id}/sensors/{sensor_type}/stats", response_model=SensorStatsResponse, tags=["Analytics"])
async def get_sensor_stats(session_id: int, sensor_type: str, database=Depends(get_db)):
    session = database.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    stats = database.sensor_stats(session_id, sensor_type)
    if not stats or stats["count"] == 0:
        raise HTTPException(status_code=404, detail=f"No data for sensor {sensor_type}")
    return stats

@app.get("/sessions/{session_id}/events", response_model=list[EventResponse], tags=["Analytics"])
async def get_events(session_id: int, severity: Optional[str] = Query(None, pattern="^(info|warning|error)$")):
    session = db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found")
    events = db.list_events(session_id, severity)
    return events

# --- Robot Configuration ---
@app.post("/cleaner/init", status_code=201, tags=["Configuration"])
async def initialize_robot(config: ConfigUpdate):
    try:
        robot_service.initialize(variant_id=12, **config.model_dump(exclude_none=True))
        return {"message": "Robot initialized"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/cleaner/config", response_model=ConfigResponse, tags=["Configuration"])
async def get_config():
    if not robot_service.robot:
        raise HTTPException(status_code=400, detail="Robot not initialized")
    return {"data": robot_service.get_config()}

@app.patch("/cleaner/config", response_model=ConfigResponse, tags=["Configuration"])
async def update_config(updates: ConfigUpdate):
    if not robot_service.robot:
        raise HTTPException(status_code=400, detail="Robot not initialized")
    robot_service.update_config(**updates.model_dump(exclude_none=True))
    return {"data": robot_service.get_config()}

# --- Control ---
@app.post("/cleaner/scenario/start", tags=["Control"])
async def start_scenario(req: ScenarioRequest, background_tasks: BackgroundTasks):
    if robot_service.robot is None:
        raise HTTPException(status_code=400, detail="Robot not initialized")
    if robot_service.status == RobotStatus.RUNNING:
        raise HTTPException(status_code=409, detail="Scenario already running")
    background_tasks.add_task(robot_service.run_scenario, req.scenario)
    return {"message": f"Scenario {req.scenario} started"}

@app.get("/sessions/latest/sensors", tags=["Sessions"])
async def latest_sensors(limit: int = Query(10, ge=1, le=100), database=Depends(get_db)):
    session = database.get_latest_session()
    if not session:
        raise HTTPException(status_code=404, detail="No sessions found")
    session_id = session["session_id"]
    data = database.get_last_sensor_readings(session_id, limit)
    return {"session_id": session_id, "latest_sensors": data}

@app.get("/sessions/latest/actuators", tags=["Sessions"])
async def latest_actuators(limit: int = Query(10, ge=1, le=100), database=Depends(get_db)):
    session = database.get_latest_session()
    if not session:
        raise HTTPException(status_code=404, detail="No sessions found")
    session_id = session["session_id"]
    data = database.get_last_actuator_commands(session_id, limit)
    return {"session_id": session_id, "latest_actuators": data}

# @app.get("/sessions/latest/events", tags=["Sessions"])
# async def latest_events(limit: int = Query(10, ge=1, le=100), database=Depends(get_db)):
#     session = database.get_latest_session()
#     if not session:
#         raise HTTPException(status_code=404, detail="No sessions found")
#     session_id = session["session_id"]
#     data = database.get_last_events(session_id, limit)
#     return {"session_id": session_id, "latest_events": data}

@app.post("/cleaner/scenario/stop", tags=["Control"])
async def stop_scenario():
    if robot_service.status != RobotStatus.RUNNING:
        raise HTTPException(status_code=400, detail="No scenario running")
    robot_service.stop_scenario()
    return {"message": "Scenario stopped"}

# --- Monitoring ---
# @app.get("/sensor", response_model=SensorResponse)
# async def get_sensor():
#     data = robot_service.get_sensor()
#     if not isinstance(data, dict):
#         data = {"position_x": 0.0, "position_y": 0.0, "bumper_triggered": 0}
#     return {"data": data}

@app.get("/cleaner/sensors/{sensor_type}", response_model=SensorResponse, tags=["Monitoring"])
async def get_sensor_type(sensor_type: str):
    if not robot_service.robot:
        raise HTTPException(status_code=400, detail="Robot not initialized")
    sensor_data = robot_service.get_sensor_state()
    if sensor_type not in sensor_data:
        raise HTTPException(status_code=404, detail=f"Sensor '{sensor_type}' not found")
    return {"data": {sensor_type: sensor_data[sensor_type]}}

@app.get("/cleaner/actuators/{actuator}", response_model=ActuatorResponse, tags=["Monitoring"])
async def get_actuator(actuator: str):
    if not robot_service.robot:
        raise HTTPException(status_code=400, detail="Robot not initialized")
    actuator_data = robot_service.get_actuator_state()
    if actuator not in actuator_data:
        raise HTTPException(status_code=404, detail=f"Actuator '{actuator}' not found")
    return {"data": {actuator: actuator_data[actuator]}}

# --- Error Handling ---
@app.exception_handler(ValueError)
async def value_error_handler(request, exc):
    return JSONResponse(status_code=400, content={"error": str(exc)})

@app.exception_handler(NotImplementedError)
async def not_implemented_handler(request, exc):
    return JSONResponse(status_code=501, content={"error": f"Not implemented: {exc}"})

# --- Telemetry & Cache ---
# @app.get("/sensor/{session_id}/{sensor_type}", tags=["Telemetry"])
# async def get_sensor(session_id: int, sensor_type: str):
#     value = robot_service.get_sensor(session_id, sensor_type)
#     return {"data": {sensor_type: value}}
#
# @app.get("/stats/{sensor_type}", tags=["Telemetry"])
# async def get_stats(sensor_type: str):
#     stats = robot_service.get_statistics(sensor_type)
#     return {"data": stats}

@app.get("/cache/status", tags=["Cache Monitoring"])
async def cache_status():
    return {"data": robot_service.db.get_cache_info()}

@app.delete("/cache/clear", tags=["Cache Monitoring"])
async def clear_cache():
    robot_service.db.cache_hits = 0
    robot_service.db.cache_misses = 0
    robot_service.db.data.clear()
    return {"status": "cache cleared"}


# 3 ЛАБА
def main():
    # Параметры комнаты (в примере 0..5 по x и 0..5 по y)
    room = RoomBounds(0, 5, 0, 5)

    num_obstacles = random.randint(1, 3 )

    # Препятствия: список точечных клеток (x,y)
    obstacles = set()
    while len(obstacles) < num_obstacles:
        ox = random.randint(room.x_min + 1, room.x_max - 1)
        oy = random.randint(room.y_min + 1, room.y_max - 1)
        if (ox, oy) != (room.x_min, room.y_min):  # не ставим препятствие на старте
            obstacles.add((ox, oy))
    obstacles = list(obstacles)

    # Создаём объект робота из laba
    robot = CleanerRobot(room_bounds=room, obstacles=obstacles)

    # Симулятор и визуализатор
    sim = DiscreteSimulator(robot=robot, room_bounds=room, obstacles=obstacles, step=1)
    viz = Visualizer(room_bounds=room, obstacles=obstacles)

    # callback для визуализации
    def cb(pos, bumper, t):
        viz.update(pos, bumper, t)
        # пауза для регулировки скорости
        time.sleep(0.05 / viz.speed)  # чем выше viz.speed, тем быстрее анимация

    # запускаем симуляцию (блокирующий вызов)
    sim.run_full(callback=cb)
    viz.show()
    print("Simulation finished.")

if __name__ == "__main__":
    main()