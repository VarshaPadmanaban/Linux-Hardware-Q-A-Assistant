import re
from app.assistant.providers import BaseLLMProvider
from app.assistant.tools import ToolRegistry, ToolValidationError
from app.assistant.conversation import Conversation
from app.hardware.collector import HardwareCollector
from app.models.schemas import HardwareSummary, ToolCall


class HardwareAgent:
    def __init__(self, registry: ToolRegistry, provider: BaseLLMProvider):
        self.registry = registry
        self.provider = provider
        self.collector = HardwareCollector(registry)

    def route(self, message: str, conversation: Conversation) -> list[str]:
        text = message.lower()
        tools = []
        patterns = {
            "memory": r"\b(ram|memory|slot|upgradeable|upgrade)\b",
            "cpu": r"\b(cpu|processor|cores?|threads?|frequency)\b",
            "storage": r"\b(storage|disk|drive|ssd|hdd|nvme|sata|space|partition)\b",
            "gpu": r"\b(gpu|graphics|video card|nvidia|amd|display)\b",
            "motherboard": r"\b(motherboard|mainboard|bios|board)\b",
            "os": r"\b(os|operating system|distro|distribution|kernel|linux|windows)\b",
        }
        for name, pattern in patterns.items():
            if re.search(pattern, text):
                tools.append(name)
        if not tools and re.search(r"\b(it|this|that|available|upgradeable)\b", text):
            if conversation.last_topic:
                tools.append(conversation.last_topic)
        if not tools:
            tools = ["cpu", "memory", "storage", "gpu", "motherboard", "os"]
        return tools

    def answer(self, message: str, conversation: Conversation) -> tuple[str, list[ToolCall], bool]:
        selected = self.route(message, conversation)
        for name in selected:
            try:
                self.registry.validate(name)
            except ToolValidationError:
                continue
        summary = self.collector.collect()
        tool_calls = self._tool_calls(selected, summary)
        factual = self._deterministic_answer(message, selected, summary)
        hardware_context_used = bool(selected)
        for name in selected:
            if name in {"cpu", "memory", "storage", "gpu", "motherboard", "os"}:
                conversation.remember(name)
        if self.provider.name != "none":
            rewritten = self.provider.generate(
                "Use only this verified local hardware information to answer the question. "
                "Do not invent any facts and clearly preserve unavailable values:\n"
                f"Question: {message}\nVerified structured data: {summary.model_dump_json()}\n"
                f"Deterministic answer: {factual}\n"
                "Return a concise hardware answer."
            )
            if rewritten:
                return rewritten, tool_calls, hardware_context_used
        return factual, tool_calls, hardware_context_used

    def _tool_calls(self, selected: list[str], summary: HardwareSummary) -> list[ToolCall]:
        calls = []
        for name in selected:
            source = {"cpu": summary.cpu.source, "memory": summary.memory.source,
                      "storage": "lsblk and df" if summary.storage else None,
                      "gpu": summary.gpu[0].source if summary.gpu else None,
                      "motherboard": summary.motherboard.source,
                      "os": summary.os.source}.get(name)
            error = None
            status = "ok"
            if name == "memory" and summary.memory.error:
                error, status = summary.memory.error, "error"
            elif name == "storage" and not summary.storage:
                error, status = "No storage devices were returned", "error"
            elif name == "gpu" and not summary.gpu:
                error, status = "No GPU data was returned", "error"
            elif name in {"cpu"} and not source:
                error, status = "CPU source was unavailable", "error"
            calls.append(ToolCall(name=name, status=status, source=source, error=error))
        return calls

    def _deterministic_answer(self, message: str, selected: list[str], s: HardwareSummary) -> str:
        text = message.lower()
        if re.search(r"\b(hello|hi|hey)\b", text):
            return "Hello. Ask me about your CPU, RAM, storage, GPU, motherboard, or operating system."
        if re.search(r"\b(ram|memory|slot)\b", text) or "memory" in selected:
            if s.memory.total_bytes is not None:
                gib = s.memory.total_bytes / (1024**3)
                avail = s.memory.available_bytes / (1024**3) if s.memory.available_bytes is not None else None
                answer = f"Installed RAM: {gib:.1f} GiB"
                if avail is not None:
                    answer += f"; currently available: {avail:.1f} GiB"
                answer += f". Source: {s.memory.source or 'local memory inspection'}."
                if s.memory.occupied_slots is None:
                    answer += " Occupied slot count and maximum supported RAM capacity could not be determined without reliable memory or motherboard data."
                return answer
            return f"RAM could not be retrieved. {s.memory.error or 'The local memory inspection did not provide a value.'}"
        if re.search(r"\b(cpu|processor|cores?|threads?|frequency)\b", text) or "cpu" in selected:
            if s.cpu.model or s.cpu.threads or s.cpu.cores:
                parts = []
                if s.cpu.model:
                    parts.append(f"Processor: {s.cpu.model}")
                if s.cpu.cores:
                    parts.append(f"{s.cpu.cores} cores")
                if s.cpu.threads:
                    parts.append(f"{s.cpu.threads} threads")
                if s.cpu.max_frequency_mhz:
                    parts.append(f"maximum {s.cpu.max_frequency_mhz:.0f} MHz")
                return ", ".join(parts) + f". Source: {s.cpu.source or 'local CPU inspection'}."
            return "CPU information could not be verified with the local tools."
        if re.search(r"\b(storage|disk|drive|ssd|hdd|nvme|sata|space|partition)\b", text) or "storage" in selected:
            if not s.storage:
                return "Storage information could not be retrieved. The lsblk utility or approved storage inspection may be unavailable."
            lines = []
            for d in s.storage:
                details = d.name
                if d.capacity_bytes is not None:
                    details += f" ({d.capacity_bytes / (1024**3):.1f} GiB)"
                if d.classification:
                    details += f", {d.classification}"
                if d.interface:
                    details += f", {d.interface}"
                if d.mount_point:
                    details += f", mounted at {d.mount_point}"
                lines.append(details)
            return "Storage devices: " + "; ".join(lines) + ". Source: lsblk."
        if re.search(r"\b(gpu|graphics|video card|nvidia|amd|display)\b", text) or "gpu" in selected:
            if not s.gpu:
                return "A GPU could not be verified with local inspection (lspci or CIM)."
            return "GPU: " + "; ".join(
                f"{g.model or 'Unknown model'}" + (f" ({g.vendor})" if g.vendor else "")
                for g in s.gpu
            ) + f". Source: {s.gpu[0].source or 'local GPU inspection'}."
        if re.search(r"\b(motherboard|mainboard|bios|board)\b", text) or "motherboard" in selected:
            board = s.motherboard
            parts = []
            if board.manufacturer:
                parts.append(f"Manufacturer: {board.manufacturer}")
            if board.model:
                parts.append(f"Model: {board.model}")
            if board.bios_version:
                parts.append(f"BIOS: {board.bios_version}")
            if not parts:
                return "Motherboard or BIOS information could not be verified. dmidecode may require read access or be unavailable."
            return "; ".join(parts) + f". Source: {board.source or 'local motherboard inspection'}."
        if re.search(r"\b(os|operating system|distro|distribution|kernel|linux|windows)\b", text) or "os" in selected:
            return f"Operating system: {s.os.name}" + (f" {s.os.version}" if s.os.version else "") + \
                   (f"; kernel: {s.os.kernel}" if s.os.kernel else "") + f". Source: {s.os.source or 'local OS inspection'}."
        if re.search(r"\b(difference|cpu.*gpu|gpu.*cpu)\b", text):
            return "The CPU is the general-purpose processor that runs applications and coordinates tasks. The GPU specializes in graphics and parallel workloads."
        return ("I can answer about this machine's CPU, RAM, storage, GPU, motherboard, BIOS, or operating system. "
                "Try asking a specific hardware question.")
