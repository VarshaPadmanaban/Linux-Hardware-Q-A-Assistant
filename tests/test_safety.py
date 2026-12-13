from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.assistant.tools import ToolRegistry
from app.assistant.conversation import Conversation
from app.assistant.providers import BaseLLMProvider
from app.assistant.agent import HardwareAgent


@patch("app.hardware.collector.platform.system", return_value="windows")
@patch("app.hardware.windows.WindowsCollector.collect_os")
def test_api_health(mock_os, mock_system):
    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_unknown_hardware_answer():
    agent = HardwareAgent(ToolRegistry(), BaseLLMProvider())
    with patch.object(agent.collector, "collect") as collect:
        collect.return_value = HardwareSummaryForTest()
        answer, calls, used = agent.answer("How much RAM do I have?", Conversation())
        assert "could not" in answer.lower()


class HardwareSummaryForTest:
    operating_system = "unknown"
    cpu = type("CPU", (), {"model": None, "cores": None, "threads": None,
                           "max_frequency_mhz": None, "source": None})()
    memory = type("Memory", (), {"total_bytes": None, "available_bytes": None,
                                 "error": "permission denied", "source": None,
                                 "occupied_slots": None})()
    storage = []
    gpu = []
    motherboard = type("Board", (), {"model": None, "manufacturer": None,
                                     "bios_version": None, "source": None})()
    os = type("OS", (), {"name": "Unknown", "version": None, "kernel": None, "source": None})()
    errors = []
    def model_dump_json(self):
        return "{}"
