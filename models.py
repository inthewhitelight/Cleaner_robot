from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List

# -------------------- Sessions --------------------
class SessionCreate(BaseModel):
    variant_id: int

class SessionEnd(BaseModel):
    status: str

class SessionResponse(BaseModel):
    id: int
    variant_id: int
    status: str
    started_at: Optional[str] = None
    ended_at: Optional[str] = None

# -------------------- Logging --------------------
class SensorReading(BaseModel):
    sensor_type: str
    value: float
    unit: str

class ActuatorCommand(BaseModel):
    actuator_type: str
    command: str
    status: str

class EventLog(BaseModel):
    event_type: str
    severity: str
    message: str

class SensorStatsResponse(BaseModel):
    sensor_type: str
    count: int
    min_value: float
    max_value: float
    avg_value: float

class EventResponse(BaseModel):
    event_type: str
    severity: str
    message: str
    timestamp: Optional[str]

# -------------------- Robot Configuration --------------------
class RobotConfig(BaseModel):
    room_width: int
    room_height: int
    step: float
    brush_active: bool

class ConfigUpdate(BaseModel):
    room_width: Optional[int] = None
    room_height: Optional[int] = None
    step: Optional[float] = None
    brush_active: Optional[bool] = None

class ScenarioRequest(BaseModel):
    scenario: str

# -------------------- Status --------------------
class StatusResponse(BaseModel):
    status: str
    scenario: Optional[str] = None
    error: Optional[str] = None
    variant_id: Optional[int] = None

# -------------------- Monitoring --------------------
class SensorResponse(BaseModel):
    data: Dict[str, Any]  # sensor_type -> value

class ActuatorResponse(BaseModel):
    data: Dict[str, Any]  # actuator_type -> value

class ConfigResponse(BaseModel):
    data: Dict[str, Any]  # room_width, room_height, step, brush_active
