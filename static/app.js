const chat = document.querySelector("#chat");
const form = document.querySelector("#chat-form");
const input = document.querySelector("#message");
const sendButton = document.querySelector("#send-button");
const resetButton = document.querySelector("#reset-button");
const sessionId = crypto.randomUUID ? crypto.randomUUID() : String(Date.now());

function addMessage(role, text, toolCalls) {
  const message = document.createElement("article");
  message.className = `message ${role}`;
  const content = document.createElement("div");
  content.textContent = text;
  message.appendChild(content);
  if (toolCalls && toolCalls.length) {
    const tools = document.createElement("div");
    tools.className = "tools";
    for (const call of toolCalls) {
      const badge = document.createElement("span");
      badge.className = `tool ${call.status === "error" ? "error" : ""}`;
      badge.textContent = `${call.name}: ${call.status}`;
      badge.title = call.error || call.source || call.name;
      tools.appendChild(badge);
    }
    message.appendChild(tools);
  }
  chat.appendChild(message);
  chat.scrollTop = chat.scrollHeight;
  return message;
}

async function sendMessage(message) {
  addMessage("user", message);
  input.value = "";
  sendButton.disabled = true;
  const loading = document.createElement("div");
  loading.className = "loading";
  loading.textContent = "Inspecting local hardware...";
  chat.appendChild(loading);

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({session_id: sessionId, message})
    });
    if (!response.ok) throw new Error(`Request failed (${response.status})`);
    const data = await response.json();
    loading.remove();
    addMessage("assistant", data.response, data.tool_calls);
  } catch (error) {
    loading.remove();
    addMessage("assistant", `I could not complete the inspection: ${error.message}`);
  } finally {
    sendButton.disabled = false;
    input.focus();
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const message = input.value.trim();
  if (message) sendMessage(message);
});

document.querySelectorAll("[data-question]").forEach((button) => {
  button.addEventListener("click", () => sendMessage(button.dataset.question));
});

resetButton.addEventListener("click", async () => {
  try {
    await fetch("/api/chat/reset", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({session_id: sessionId})
    });
  } finally {
    chat.replaceChildren();
  }
});
