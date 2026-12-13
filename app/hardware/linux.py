import platform
from app.models.schemas import CPUInfo, MemoryInfo, StorageDevice, GPUInfo, MotherboardInfo, OSInfo
from app.hardware.parser import (
    parse_lscpu, parse_cpuinfo, parse_meminfo, parse_free, parse_lsblk, parse_lspci,
    parse_os_release,
)
from app.assistant.tools import ToolRegistry, read_text_file


class LinuxCollector:
    def __init__(self, registry: ToolRegistry):
        self.registry = registry
        self.errors: list[str] = []

    def collect_cpu(self) -> CPUInfo:
        text, error = self.registry.execute_command("lscpu", [])
        if error:
            text, proc_error = read_text_file("/proc/cpuinfo", self.registry.max_output_chars)
            if proc_error:
                self.errors.append(f"CPU: {error}; {proc_error}")
                return CPUInfo(source="/proc/cpuinfo")
            data = parse_cpuinfo(text)
            data["architecture"] = platform.machine() or None
            return CPUInfo(**data, source="/proc/cpuinfo")
        data = parse_lscpu(text)
        return CPUInfo(**data, source="lscpu")

    def collect_memory(self) -> MemoryInfo:
        text, error = self.registry.execute_command("free", ["-b"])
        if not error:
            data = parse_free(text)
            if data:
                return MemoryInfo(**data, source="free")
        proc, proc_error = read_text_file("/proc/meminfo", self.registry.max_output_chars)
        if proc_error:
            self.errors.append(f"Memory: {error or proc_error}")
            return MemoryInfo(error=error or proc_error, source="/proc/meminfo")
        data = parse_meminfo(proc)
        data["source"] = "/proc/meminfo"
        return MemoryInfo(**data)

    def collect_storage(self) -> list[StorageDevice]:
        text, error = self.registry.execute_command(
            "lsblk", ["-P", "-b", "-o", "NAME,KNAME,TYPE,TRAN,SIZE,FSTYPE,MOUNTPOINT,MODEL,ROTA"]
        )
        if error:
            self.errors.append(f"Storage: {error}")
            return []
        return [StorageDevice(**item) for item in parse_lsblk(text)]

    def collect_gpu(self) -> list[GPUInfo]:
        text, error = self.registry.execute_command("lspci", ["-mm", "-nn"])
        if error:
            self.errors.append(f"GPU: {error}")
            return []
        return [GPUInfo(**item, source="lspci") for item in parse_lspci(text)]

    def collect_motherboard(self) -> MotherboardInfo:
        text, error = self.registry.execute_command("dmidecode", ["-t", "baseboard"])
        if error:
            return MotherboardInfo(source="dmidecode",)
        manufacturer = model = None
        for line in text.splitlines():
            if "Manufacturer:" in line:
                manufacturer = line.split(":", 1)[1].strip()
            if "Product Name:" in line:
                model = line.split(":", 1)[1].strip()
        bios_text, bios_error = self.registry.execute_command("dmidecode", ["-t", "bios"])
        bios_version = None
        if not bios_error:
            for line in bios_text.splitlines():
                if "Version:" in line:
                    bios_version = line.split(":", 1)[1].strip()
                    break
        return MotherboardInfo(manufacturer=manufacturer, model=model, bios_version=bios_version,
                               source="dmidecode")

    def collect_os(self) -> OSInfo:
        text, error = read_text_file("/etc/os-release", self.registry.max_output_chars)
        if error:
            os_name = "Linux"
            os_version = None
        else:
            data = parse_os_release(text)
            os_name = data["name"]
            os_version = data["version"]
        kernel_text, kernel_error = self.registry.execute_command("uname", ["-r"])
        kernel = None if kernel_error else kernel_text.strip()
        return OSInfo(name=os_name, version=os_version, kernel=kernel, source="/etc/os-release and uname")
