# Linux Hardware Q&A Assistant

A local FastAPI and Python assistant that inspects and answers questions about actual machine hardware. Linux is the primary target. This project also includes a Windows collector for local development on Windows; Windows inspection is not represented as Linux inspection.

## Problem and goals

The assistant reports verified hardware information rather than invented specifications. It routes natural-language questions to a fixed tool registry, parses command/API results into Pydantic models, and presents grounded answers in a chat interface.

## Architecture

```mermaid
flowchart LR
    UI[HTML/CSS/JavaScript chat] --> API[FastAPI endpoints]
    API --> Agent[Deterministic intent router]
    Agent --> Registry[Approved tool registry]
    Registry --> Linux[Linux collector]
    Registry --> Windows[Windows CIM collector]
    Linux --> Models[Pydantic hardware models]
    Windows --> Models
    Models --> Agent
    Agent --> Optional[Optional Ollama or opt-in cloud provider]
```

- Linux inspects `lscpu`, `/proc/cpuinfo`, `free`, `/proc/meminfo`, `lsblk`, `df`, `lspci`, `dmidecode`, `/etc/os-release`, and `uname`.
- Windows inspects fixed approved PowerShell/CIM queries for `Win32_Processor`, memory, disks, video controllers, baseboard/BIOS, and operating system.
- Unsupported systems return explicit unavailable values rather than guesses.

## Safety and privacy

- Every assistant tool is registered in a fixed allowlist.
- Tool arguments are rejected; raw commands and shell syntax are never accepted.
- Subprocesses use `shell=False`, resolved executables, fixed arguments, timeout, and output limits.
- No sudo, privilege escalation, state-changing command, arbitrary file tool, or generic shell endpoint exists.
- Missing executables, permission failures, malformed output, and command timeouts become structured unavailable/error results.
- Hardware stays local by default. Ollama is optional and cloud inference is disabled unless explicitly configured.
- If cloud inference is enabled, the UI/API response identifies the provider and the prompt can send summarized structured local hardware data to that provider. Review the provider terms before enabling it.
- API keys belong in `.env`, not source control.

## Setup on Windows

Requires Python 3.11 or newer.

```powershell
cd "C:\Users\varsh\OneDrive\Documents\Linux Hardware Q&A Assistant\Linux-Hardware-Q-A-Assistant"
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>.

PowerShell/CIM is the only hardware implementation used on Windows. It was designed for local testing and is separate from Linux collection.

## Setup on Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python -m uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. Install optional utilities as needed (`util-linux`, `pciutils`, `dmidecode`). The application checks utility availability and returns unavailable information when utilities or permissions are missing.

## Optional LLM providers

The deterministic router works without an LLM.

### Ollama

Set in `.env`:

```text
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2
```

Ollama inference is local, but hardware facts are still derived by the registered inspectors and provided to the model only as a grounded prompt.

### Opt-in cloud provider

Set:

```text
LLM_PROVIDER=cloud
CLOUD_API_KEY=your_key
CLOUD_BASE_URL=https://api.openai.com/v1
CLOUD_MODEL=gpt-4o-mini
```

This is opt-in. It sends the question and structured hardware summary to the configured compatible endpoint for response rewriting. `LLM_PROVIDER=none` keeps inference disabled.

## API

- `GET /api/health`
- `GET /api/hardware/summary`
- `POST /api/chat` with `{"session_id":"example","message":"How much RAM do I have?"}`
- `POST /api/chat/reset` with `{"session_id":"example"}`

There is no arbitrary command execution endpoint.

## Tests

```powershell
python -m pytest -q
```

The tests use mocked subprocesses and fixtures. They do not claim live Linux hardware verification.

## Example behavior

- “How much RAM do I have?” -> memory tool
- “Which processor am I using?” -> CPU tool
- “Is my SSD NVMe or SATA?” -> storage tool
- “Which GPU do I have?” -> GPU tool
- “What is my motherboard model?” -> motherboard tool
- “What operating system am I running?” -> OS tool
- “What about my GPU?” after a RAM question -> follow-up memory from conversation context

Unverified RAM slots, maximum RAM capacity, SSD interface, GPU upgrade compatibility, motherboard limits, and BIOS values remain unavailable unless the local data supports them.

## Known limitations

- Live Linux hardware has not been claimed or tested in this Windows development environment unless you run and verify the test environment on Linux.
- A DIMM slot count is not inferred from `MemTotal`.
- Maximum motherboard RAM capacity and upgrade compatibility require reliable manufacturer or DMI data.
- Storage interface/classification is best-effort and depends on `lsblk` fields.
- `dmidecode` may require permissions and is never run with sudo.
- Session context is held in memory and is reset by server restart.
