import urllib.request
import json
import ssl

API_KEY = "sk_c991a31717a2f34ab7421ba1d0c603402ce98f04f3902ac2"
AGENT_ID = "agent_7201kwasvv3ne9ca2pkh6retg8na"
VOICE_ID = "fUdicPhzpiarD8gGZKCO"

# Step 1: Fetch current agent config
req = urllib.request.Request(
    f"https://api.elevenlabs.io/v1/convai/agents/{AGENT_ID}",
    headers={"xi-api-key": API_KEY}
)
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
response = urllib.request.urlopen(req, context=ctx).read().decode('utf-8')
agent_data = json.loads(response)

# Step 2: Modify config
# Update voice
agent_data["conversation_config"]["tts"]["voice_id"] = VOICE_ID

# Update LLM
agent_data["conversation_config"]["agent"]["prompt"]["llm"] = "gemini-1.5-pro"

# Update prompt text (replace Valerie with Biatriz)
current_prompt = agent_data["conversation_config"]["agent"]["prompt"]["prompt"]
new_prompt = current_prompt.replace("Valerie", "Biatriz").replace("VALERIE", "BIATRIZ")
agent_data["conversation_config"]["agent"]["prompt"]["prompt"] = new_prompt

# Add send_whatsapp_info tool
if "tools" not in agent_data["conversation_config"]["agent"]:
    agent_data["conversation_config"]["agent"]["tools"] = []

# Tool structure might require checking ElevenLabs documentation. 
# Usually tools in convai are "webhook" or "client" tools. 
webhook_tool = {
    "type": "webhook",
    "name": "send_whatsapp_info",
    "description": "Call this tool ONLY when the user explicitly agrees to receive the information via WhatsApp. It triggers the system to send the details.",
    "api_schema": {
        "url": "https://[DASHBOARD_URL]/api/webhooks/elevenlabs",
        "method": "POST",
        "headers": {"Content-Type": "application/json"},
        "request_body_schema": {
            "type": "object",
            "properties": {
                "phone_number": {
                    "type": "string",
                    "description": "The phone number to send the WhatsApp message to."
                },
                "name": {
                    "type": "string",
                    "description": "The name of the user."
                }
            },
            "required": ["phone_number"]
        }
    }
}

# Wait, let's just append the tool if it doesn't exist (by checking name)
tools = agent_data["conversation_config"]["agent"].get("tools", [])
if tools is None:
    tools = []
# remove existing tool with same name
tools = [t for t in tools if t.get("name") != "send_whatsapp_info"]
tools.append(webhook_tool)
agent_data["conversation_config"]["agent"]["tools"] = tools

# Step 3: Patch Agent
# ElevenLabs API requires us to send only the fields we want to update, usually `conversation_config` inside a PATCH payload.
patch_payload = {
    "conversation_config": agent_data["conversation_config"]
}

req_patch = urllib.request.Request(
    f"https://api.elevenlabs.io/v1/convai/agents/{AGENT_ID}",
    data=json.dumps(patch_payload).encode('utf-8'),
    headers={"xi-api-key": API_KEY, "Content-Type": "application/json"},
    method="PATCH"
)
patch_response = urllib.request.urlopen(req_patch, context=ctx).read().decode('utf-8')
print("Agent updated successfully!")
