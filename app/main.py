from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.assistant.tools import ToolRegistry
from app.assistant.providers import create_provider
from app.assistant.conversation import ConversationStore
from app.assistant.agent import HardwareAgent
from app.hardware.collector import HardwareCollector
from app.models.schemas import ChatRequest, ChatResponse


settings = get_settings()
registry = ToolRegistry(
    timeout=settings.tool_timeout_seconds,
    max_output_chars=settings.max_output_chars,
)
provider = create_provider(settings)
conversations = ConversationStore()
agent = HardwareAgent(registry, provider)
collector = HardwareCollector(registry)

app = FastAPI(title="Linux Hardware Q&A Assistant", version="1.0.0")
static_dir = Path(__file__).resolve().parent.parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=static_dir), name="static")


@app.get("/")
async def index():
    return FileResponse(static_dir / "index.html")


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "llm_provider": provider.name,
        "cloud_inference_enabled": provider.name == "cloud",
    }


@app.get("/api/hardware/summary")
async def hardware_summary():
    return collector.collect()


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    conversation = conversations.get(request.session_id)
    response, tools, used = agent.answer(request.message, conversation)
    return ChatResponse(
        session_id=request.session_id,
        response=response,
        tool_calls=tools,
        provider=provider.name,
        hardware_context_used=used,
    )


@app.post("/api/chat/reset")
async def reset_chat(payload: dict):
    session_id = payload.get("session_id", "default")
    conversations.reset(str(session_id))
    return {"session_id": session_id, "status": "reset"}
