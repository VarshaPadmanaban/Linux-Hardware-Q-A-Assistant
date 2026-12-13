import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


class ToolValidationError(ValueError):
    pass


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    arguments: tuple[str, ...] = ()
    source: str = ""


class ToolRegistry:
    def __init__(self, timeout: float = 8.0, max_output_chars: int = 100_000):
        self.timeout = timeout
        self.max_output_chars = max_output_chars
        self._tools: dict[str, ToolSpec] = {
            "cpu": ToolSpec("cpu", "Inspect CPU model, architecture and core information.", source="lscpu or /proc/cpuinfo"),
            "memory": ToolSpec("memory", "Inspect installed and available physical memory.", source="free or /proc/meminfo"),
            "storage": ToolSpec("storage", "Inspect disks and mounted storage.", source="lsblk and df"),
            "gpu": ToolSpec("gpu", "Inspect graphics and PCI display devices.", source="lspci"),
            "motherboard": ToolSpec("motherboard", "Inspect motherboard and BIOS information.", source="dmidecode or approved system APIs"),
            "os": ToolSpec("os", "Inspect operating system and kernel information.", source="/etc/os-release and uname"),
        }

    def list_tools(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def validate(self, name: str, arguments: dict | None = None) -> ToolSpec:
        if name not in self._tools:
            raise ToolValidationError(f"Unregistered tool: {name}")
        if arguments:
            raise ToolValidationError("This tool registry does not accept arguments.")
        return self._tools[name]

    def execute_command(self, executable: str, args: list[str]) -> tuple[str, str | None]:
        resolved = shutil.which(executable)
        if not resolved:
            return "", f"Required executable is unavailable: {executable}"
        try:
            result = subprocess.run(
                [resolved, *args],
                shell=False,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return "", f"Command timed out after {self.timeout:.1f} seconds"
        except (OSError, PermissionError) as exc:
            return "", f"Command could not be executed: {exc}"
        if result.returncode != 0:
            return "", (result.stderr or f"Command exited with status {result.returncode}").strip()[:4000]
        stdout = result.stdout[: self.max_output_chars]
        if len(result.stdout) > self.max_output_chars:
            stdout += "\n[output truncated]"
        return stdout, None


def read_text_file(path: str, max_output_chars: int = 100_000) -> tuple[str, str | None]:
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
        if len(text) > max_output_chars:
            text = text[:max_output_chars] + "\n[output truncated]"
        return text, None
    except (FileNotFoundError, PermissionError, OSError) as exc:
        return "", f"Could not read {path}: {exc}"
