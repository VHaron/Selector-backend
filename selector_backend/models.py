from typing import Any, Dict, List
from pydantic import BaseModel, Field


class BaseAuthReq(BaseModel):
    session_token: str


class PresetData(BaseModel):
    name: str
    items: List[Dict[str, Any]]


class SavePresetsRequest(BaseAuthReq):
    presets: List[PresetData]


class SaveSettingsRequest(BaseAuthReq):
    selected_rooms: list[str]
    active_formats: dict = Field(default_factory=lambda: {"isPko": True, "isFreezeout": True, "isTurbo": True})
    is_compact: bool = False
    sort_order: str = "time"


class SaveNotesRequest(BaseAuthReq):
    notes: dict


class SessionData(BaseModel):
    id: str
    date: str
    total_buyin: float
    total_cashes: float
    profit: float
    tournaments_count: int


class SaveSessionHistoryRequest(BaseAuthReq):
    session_data: SessionData


class ClearSessionHistoryRequest(BaseAuthReq):
    pass


class SaveGridRequest(BaseAuthReq):
    grid: List[Dict[str, Any]]


class SaveNamedGridRequest(BaseAuthReq):
    name: str = Field(min_length=1, max_length=80)
    grid: List[Dict[str, Any]]


class SaveBalancesRequest(BaseAuthReq):
    balances: Dict[str, float]