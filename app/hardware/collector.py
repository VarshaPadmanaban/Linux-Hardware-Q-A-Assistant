import platform
from app.assistant.tools import ToolRegistry
from app.models.schemas import HardwareSummary
from app.hardware.linux import LinuxCollector
from app.hardware.windows import WindowsCollector


class HardwareCollector:
    def __init__(self, registry: ToolRegistry):
        self.registry = registry

    def collect(self) -> HardwareSummary:
        system = platform.system().lower()
        if system == "linux":
            impl = LinuxCollector(self.registry)
            operating_system = "linux"
        elif system == "windows":
            impl = WindowsCollector(self.registry)
            operating_system = "windows"
        else:
            impl = None
            operating_system = "unknown"
        if impl is None:
            from app.models.schemas import CPUInfo, MemoryInfo, OSInfo, MotherboardInfo
            return HardwareSummary(operating_system="unknown", os=OSInfo(name=system or "Unknown"),
                                   cpu=CPUInfo(), memory=MemoryInfo(error="Unsupported operating system"),
                                   motherboard=MotherboardInfo(),
                                   errors=["Unsupported operating system"])
        summary = HardwareSummary(
            operating_system=operating_system,
            os=impl.collect_os(),
            cpu=impl.collect_cpu(),
            memory=impl.collect_memory(),
            storage=impl.collect_storage(),
            gpu=impl.collect_gpu(),
            motherboard=impl.collect_motherboard(),
            errors=impl.errors,
        )
        return summary
