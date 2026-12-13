import subprocess
from unittest.mock import patch

from app.assistant.tools import ToolRegistry, ToolValidationError


def test_registered_tool():
    registry = ToolRegistry()
    assert registry.validate("cpu").name == "cpu"


def test_unregistered_tool_rejected():
    registry = ToolRegistry()
    try:
        registry.validate("rm")
    except ToolValidationError:
        return
    assert False, "Unregistered tool should be rejected"


def test_tool_arguments_rejected():
    registry = ToolRegistry()
    try:
        registry.validate("cpu", {"command": "cat /etc/passwd"})
    except ToolValidationError:
        return
    assert False, "Tool arguments should be rejected"


def test_shell_injection_not_accepted():
    registry = ToolRegistry()
    try:
        registry.validate("memory", {"command": "free; rm -rf /"})
    except ToolValidationError:
        return
    assert False


@patch("app.assistant.tools.shutil.which", return_value=None)
def test_missing_utility(mock_which):
    output, error = ToolRegistry().execute_command("lscpu", [])
    assert output == ""
    assert "unavailable" in error


@patch("app.assistant.tools.shutil.which", return_value="free")
@patch("app.assistant.tools.subprocess.run",
       side_effect=subprocess.TimeoutExpired(cmd="free", timeout=8))
def test_timeout(mock_run, mock_which):
    output, error = ToolRegistry(timeout=8).execute_command("free", ["-b"])
    assert output == ""
    assert "timed out" in error
