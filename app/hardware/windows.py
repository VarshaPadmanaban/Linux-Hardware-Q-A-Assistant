from app.models.schemas import CPUInfo, MemoryInfo, StorageDevice, GPUInfo, MotherboardInfo, OSInfo
from app.assistant.tools import ToolRegistry
from app.hardware.parser import parse_windows_json


class WindowsCollector:
    def __init__(self, registry: ToolRegistry):
        self.registry = registry
        self.errors: list[str] = []

    def _ps(self, script: str) -> tuple[list | dict, str | None]:
        text, error = self.registry.execute_command(
            "powershell.exe",
            ["-NoProfile", "-NonInteractive", "-Command", script],
        )
        if error:
            return [], error
        data = parse_windows_json(text)
        return (data if isinstance(data, list) else [data]) if isinstance(data, list) or isinstance(data, dict) else [], None

    def collect_cpu(self) -> CPUInfo:
        script = "Get-CimInstance Win32_Processor | Select-Object Name,Architecture,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed | ConvertTo-Json -Compress"
        data, error = self._ps(script)
        if error:
            self.errors.append(f"CPU: {error}")
            return CPUInfo(source="PowerShell/CIM Win32_Processor")
        item = data[0] if data else {}
        return CPUInfo(model=item.get("Name"), architecture=str(item.get("Architecture")) if item.get("Architecture") is not None else None,
                       cores=item.get("NumberOfCores"), threads=item.get("NumberOfLogicalProcessors"),
                       max_frequency_mhz=item.get("MaxClockSpeed"), source="PowerShell/CIM Win32_Processor")

    def collect_memory(self) -> MemoryInfo:
        script = "Get-CimInstance Win32_OperatingSystem | Select-Object TotalVisibleMemorySize,FreePhysicalMemory | ConvertTo-Json -Compress"
        data, error = self._ps(script)
        if error:
            self.errors.append(f"Memory: {error}")
            return MemoryInfo(error=error, source="PowerShell/CIM Win32_OperatingSystem")
        item = data[0] if data else {}
        total = item.get("TotalVisibleMemorySize")
        available = item.get("FreePhysicalMemory")
        total_bytes = int(total) * 1024 if total is not None else None
        available_bytes = int(available) * 1024 if available is not None else None
        used = total_bytes - available_bytes if total_bytes is not None and available_bytes is not None else None
        return MemoryInfo(total_bytes=total_bytes, available_bytes=available_bytes, used_bytes=used,
                          source="PowerShell/CIM Win32_OperatingSystem")

    def collect_storage(self) -> list[StorageDevice]:
        script = "Get-CimInstance Win32_DiskDrive | Select-Object DeviceID,MediaType,Size,Model,InterfaceType | ConvertTo-Json -Compress"
        data, error = self._ps(script)
        if error:
            self.errors.append(f"Storage: {error}")
            return []
        result = []
        for item in data:
            media = str(item.get("MediaType") or "").lower()
            interface = item.get("InterfaceType")
            interface = interface if str(interface).lower() in {"nvme", "sata", "ide"} else None
            classification = "SSD" if "ssd" in media or "solid state" in media else None
            result.append(StorageDevice(
                name=str(item.get("DeviceID") or "Unknown"),
                type=item.get("MediaType"),
                capacity_bytes=item.get("Size"),
                interface=interface,
                classification=classification,
                model=item.get("Model"),
            ))
        partition_script = "Get-CimInstance Win32_LogicalDisk | Select-Object DeviceID,FileSystem,Size,FreeSpace,VolumeName | ConvertTo-Json -Compress"
        partitions, partition_error = self._ps(partition_script)
        if partition_error:
            self.errors.append(f"Partitions: {partition_error}")
        else:
            for item in partitions:
                result.append(StorageDevice(
                    name=str(item.get("DeviceID") or "Unknown"),
                    type="partition",
                    capacity_bytes=item.get("Size"),
                    filesystem=item.get("FileSystem"),
                    mount_point=item.get("DeviceID"),
                    model=item.get("VolumeName"),
                ))
        return result

    def collect_gpu(self) -> list[GPUInfo]:
        script = "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterCompatibility,DriverVersion,PNPDeviceID | ConvertTo-Json -Compress"
        data, error = self._ps(script)
        if error:
            self.errors.append(f"GPU: {error}")
            return []
        return [GPUInfo(model=item.get("Name"), vendor=item.get("AdapterCompatibility"),
                        device_info=item.get("PNPDeviceID"), source="PowerShell/CIM Win32_VideoController")
                for item in data]

    def collect_motherboard(self) -> MotherboardInfo:
        script = "Get-CimInstance Win32_BaseBoard | Select-Object Manufacturer,Product,Version | ConvertTo-Json -Compress"
        board, error = self._ps(script)
        if error:
            self.errors.append(f"Motherboard: {error}")
            return MotherboardInfo(source="PowerShell/CIM Win32_BaseBoard")
        item = board[0] if board else {}
        bios_script = "Get-CimInstance Win32_BIOS | Select-Object SMBIOSBIOSVersion | ConvertTo-Json -Compress"
        bios, bios_error = self._ps(bios_script)
        if bios_error:
            self.errors.append(f"BIOS: {bios_error}")
        bios_item = bios[0] if bios else {}
        return MotherboardInfo(manufacturer=item.get("Manufacturer"), model=item.get("Product"),
                               bios_version=bios_item.get("SMBIOSBIOSVersion"),
                               source="PowerShell/CIM Win32_BaseBoard and Win32_BIOS")

    def collect_os(self) -> OSInfo:
        script = "Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber | ConvertTo-Json -Compress"
        data, error = self._ps(script)
        if error:
            self.errors.append(f"Operating system: {error}")
            return OSInfo(name="Windows", source="PowerShell/CIM Win32_OperatingSystem")
        item = data[0] if data else {}
        import platform
        return OSInfo(name=item.get("Caption") or "Windows", version=item.get("Version"),
                      kernel=item.get("BuildNumber"),
                      source="PowerShell/CIM Win32_OperatingSystem")
