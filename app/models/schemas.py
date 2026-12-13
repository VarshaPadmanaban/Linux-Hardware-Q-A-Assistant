from typing import Literal
from pydantic import BaseModel, Field


class Unavailable(BaseModel):
    status: Literal["unavailable"] = "unavailable"
    reason: str


class CPUInfo(BaseModel):
    model: str | None = None
    architecture: str | None = None
    cores: int | None = None
    threads: int | None = None
    max_frequency_mhz: float | None = None
    current_frequency_mhz: float | None = None
    source: str | None = None


class MemoryInfo(BaseModel):
    total_bytes: int | None = None
    available_bytes: int | None = None
    used_bytes: int | None = None
    occupied_slots: int | None = None
    slots: list[dict] = Field(default_factory=list)
    source: str | None = None
    error: str | None = None


class StorageDevice(BaseModel):
    name: str
    type: str | None = None
    capacity_bytes: int | None = None
    filesystem: str | None = None
    mount_point: str | None = None
    interface: str | None = None
    classification: str | None = None
    model: str | None = None


class GPUInfo(BaseModel):
    model: str | None = None
    vendor: str | None = None
    device_info: str | None = None
    source: str | None = None


class MotherboardInfo(BaseModel):
    manufacturer: str | None = None
    model: str | None = None
    bios_version: str | None = None
    max_memory_capacity_bytes: int | None = None
    source: str | None = None


class OSInfo(BaseModel):
    name: str
    version: str | None = None
    kernel: str | None = None
    source: str | None = None


class HardwareSummary(BaseModel):
    operating_system: Literal["linux", "windows", "unknown"]
    os: OSInfo
    cpu: CPUInfo
    memory: MemoryInfo
    storage: list[StorageDevice] = Field(default_factory=list)
    gpu: list[GPUInfo] = Field(default_factory=list)
    motherboard: MotherboardInfo
    errors: list[str] = Field(default_factory=list)


class ToolCall(BaseModel):
    name: str
    status: Literal["ok", "error"]
    source: str | None = None
    error: str | None = None


class ChatRequest(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=128)
    message: str = Field(min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    session_id: str
    response: str
    tool_calls: list[ToolCall] = Field(default_factory=list)
    provider: str
    hardware_context_used: bool = False
