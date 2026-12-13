import json
import re
import shlex


def parse_lscpu(text: str) -> dict:
    values = {}
    for line in text.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            values[key.strip()] = value.strip()
    return {
        "model": values.get("Model name"),
        "architecture": values.get("Architecture"),
        "cores": int(values["Core(s) per socket"]) * int(values["Socket(s)"])
        if "Core(s) per socket" in values and "Socket(s)" in values else _parse_int(values.get("CPU(s)")),
        "threads": _parse_int(values.get("CPU(s)")),
        "max_frequency_mhz": _parse_float(values.get("CPU max MHz")),
        "current_frequency_mhz": _parse_float(values.get("CPU MHz")),
    }


def parse_cpuinfo(text: str) -> dict:
    blocks = re.split(r"\n\s*\n", text.strip())
    model = architecture = None
    threads = 0
    for line in text.splitlines():
        if line.startswith("model name") and ":" in line:
            model = line.split(":", 1)[1].strip()
        elif line.startswith("Processor") and ":" in line:
            model = model or line.split(":", 1)[1].strip()
        elif line.startswith("processor") and ":" in line:
            threads += 1
    if hasattr(__import__("platform"), "machine"):
        pass
    return {"model": model, "architecture": architecture, "threads": threads or None}


def parse_meminfo(text: str) -> dict:
    values = {}
    for line in text.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            values[key] = value.strip()
    total = _to_bytes(values.get("MemTotal"))
    available = _to_bytes(values.get("MemAvailable"))
    free = _to_bytes(values.get("MemFree"))
    used = (total - available) if total is not None and available is not None else None
    return {"total_bytes": total, "available_bytes": available, "used_bytes": used}


def parse_free(text: str) -> dict:
    for line in text.splitlines():
        if line.lower().startswith("mem:"):
            parts = line.split()
            if len(parts) >= 7:
                try:
                    total, used, available = int(parts[1]), int(parts[2]), int(parts[6])
                    return {"total_bytes": total * 1024, "used_bytes": used * 1024, "available_bytes": available * 1024}
                except ValueError:
                    return {}
    return {}


def parse_lsblk(text: str) -> list[dict]:
    devices = []
    for line in text.splitlines():
        row = {}
        for key, value in re.findall(r'([A-Z]+)="([^"]*)"', line):
            row[key] = value
        name = row.get("NAME")
        if not name:
            continue
        capacity = _parse_int(row.get("SIZE"))
        transport = (row.get("TRAN") or "").lower()
        interface = "NVMe" if "nvme" in name.lower() or transport == "nvme" else (
            "SATA" if transport in {"sata", "ata"} else None
        )
        classification = "SSD" if row.get("ROTA") == "0" else ("HDD" if row.get("ROTA") == "1" else None)
        devices.append({
            "name": name,
            "type": row.get("TYPE"),
            "capacity_bytes": capacity,
            "filesystem": row.get("FSTYPE"),
            "mount_point": row.get("MOUNTPOINT"),
            "interface": interface,
            "classification": classification,
            "model": row.get("MODEL"),
        })
    return devices


def parse_df(text: str) -> list[dict]:
    mounts = {}
    for line in text.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 6:
            mounts[parts[5]] = {"filesystem": parts[0], "mount_point": parts[5]}
    return list(mounts.values())


def parse_lspci(text: str) -> list[dict]:
    gpus = []
    for line in text.splitlines():
        if re.search(r"\b(VGA compatible controller|3D controller|Display controller)\b", line, re.I):
            parts = line.split(":", 2)
            device_info = line.strip()
            vendor = model = None
            if len(parts) >= 3:
                detail = parts[2].strip()
                match = re.match(r"([^[]+)\[([^\]]+)\]", detail)
                if match:
                    vendor = match.group(1).strip()
                    model = match.group(2).strip()
                else:
                    model = detail
            gpus.append({"model": model, "vendor": vendor, "device_info": device_info})
    return gpus


def parse_os_release(text: str) -> dict:
    values = {}
    for line in text.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key] = value.strip().strip("\"'")
    return {"name": values.get("NAME") or values.get("ID") or "Linux", "version": values.get("VERSION_ID")}


def parse_windows_json(text: str) -> list[dict] | dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return []


def _parse_int(value: str | None) -> int | None:
    try:
        return int(value) if value is not None else None
    except (ValueError, TypeError):
        return None


def _parse_float(value: str | None) -> float | None:
    try:
        return float(value) if value is not None else None
    except (ValueError, TypeError):
        return None


def _to_bytes(value: str | None) -> int | None:
    if not value:
        return None
    match = re.match(r"([\d.]+)\s*([kmgt]?i?b)?", value, re.I)
    if not match:
        return None
    number = float(match.group(1))
    unit = (match.group(2) or "b").lower()
    multipliers = {"b": 1, "kb": 1024, "kib": 1024, "mb": 1024**2, "mib": 1024**2,
                   "gb": 1024**3, "gib": 1024**3, "tb": 1024**4, "tib": 1024**4}
    return int(number * multipliers.get(unit, 1))
