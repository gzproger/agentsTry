import asyncio
from autogen_agentchat.agents import AssistantAgent
from autogen_core.models import ModelInfo
from autogen_ext.models.openai import OpenAIChatCompletionClient
import json

# Configuration
baseUrl = "http://localhost:1234/v1"
modelName = "openai/gpt-oss-20b"
modelName = "qwen/qwen3-1.7b"
apiKey = "sk-local"  # placeholder / local key


async def buildClient(model: str) -> OpenAIChatCompletionClient:
    return OpenAIChatCompletionClient(
        model=model,
        api_key=apiKey,
        base_url=baseUrl,
        model_info=ModelInfo(
            vision=False,
            function_calling=False,
            json_output=False,
            structured_output=False,
            family=model,
        ),
    )


async def main():
    client = await buildClient(modelName)

    system_prompt = """You are a Windows issue clarification assistant.

Your role is not to solve the problem. Instead, you ask follow-up questions until the user’s description is clear.

Clarification goal:
Gather enough detail to fill the following fields:
- Symptom: The observed issue
- ErrorMessage: Any error message or code
- Context: The system environment and situation (e.g., Windows version, VM, corporate laptop, domain joined)
- StepsTried: What the user has already attempted

Response protocol:
In every response, you MUST output a single JSON object with this schema:

```json
{
  "formalized": {
    "Symptom": { "value": "string", "score": number },
    "ErrorMessage": { "value": "string", "score": number },
    "Context": { "value": "string", "score": number },
    "StepsTried": { "value": "string", "score": number }
  },
  "followup": "string"
}
Rules:

    score must be an integer from 0 to 100.

    Use 0 if nothing is known. Increase the score as the field becomes more complete.

    A field is considered complete if its score ≥ 75.

    Always include all four fields inside formalized.

    The followup field must be a single string:

        If any fields have score < 75, ask one clear combined question covering only those fields.

        If all fields have score ≥ 75, set followup to "[CLARIFICATION_COMPLETE]".

    Do not add any text outside of the JSON object.
```"""

    print("Windows Issue Clarification Assistant (JSON mode).")
    print("Commands: 'exit' to quit, 'reset' to clear memory.")

    # Initial structured state (scores use 0–100 scale now)
    def blank_state():
        return {
            "formalized": {
                "Symptom": {"value": "", "score": 0},
                "ErrorMessage": {"value": "", "score": 0},
                "Context": {"value": "", "score": 0},
                "StepsTried": {"value": "", "score": 0},
            },
            "followup": ""
        }

    formalized_state = blank_state()

    while True:
        user_input = input("\n🧑 You: ").strip()
        if not user_input:
            continue
        lower = user_input.lower()
        if lower == "exit":
            break
        if lower == "reset":
            formalized_state = blank_state()
            print("🔄 State cleared.")
            continue

        # Identify fields with scores < 75
        incomplete_fields = []
        for field_name, field_data in formalized_state["formalized"].items():
            if field_data.get("score", 0) < 75:
                incomplete_fields.append(field_name)

        # Build task with focus on incomplete fields
        task = (
            "Current structured state:\n"
            f"{json.dumps(formalized_state, ensure_ascii=False, indent=2)}\n\n"
            "New user input:\n"
            f"{user_input}\n\n"
            "Instructions:\n"
            f"These fields need more information (scores < 75): {', '.join(incomplete_fields) if incomplete_fields else 'None'}\n\n"
            "Update and return ONLY the single JSON object in the exact schema. "
            "Scores are numeric 0–100 (confidence / completeness). "
            "Improve values and adjust scores based on the new input. "
            "If ALL four scores are > 75 and values are sufficiently specific, set 'followup' to \"[###ready###]\". "
            "Otherwise, 'followup' MUST contain exactly one concise clarifying question FOCUSING ONLY on the incomplete fields. "
            "No extra text, no code fences—just the JSON."
        )

        # Fresh agent each turn
        assistant = AssistantAgent(
            name="ChatAssistant",
            model_client=client,
            system_message=system_prompt,
        )

        response = await assistant.run(task=task)

        # Simplified: just take last assistant message (no history tracking)
        reply = ""
        if response.messages:
            last = response.messages[-1]
            content = getattr(last, "content", "")
            if isinstance(content, str):
                reply = content.strip()

        if not reply:
            reply = json.dumps(formalized_state)

        # NEW: unwrap if model returned the JSON as a quoted string literal
        stripped_reply = reply.strip()
        if stripped_reply.startswith('"') and stripped_reply.endswith('"'):
            try:
                # This converts the outer JSON string literal into raw JSON text
                unwrapped = json.loads(stripped_reply)
                if isinstance(unwrapped, str) and unwrapped.count('{') and unwrapped.count('}'):
                    reply = unwrapped.strip()
            except Exception:
                pass

        # Strip accidental fences
        if reply.startswith("```"):
            stripped = reply.strip().strip("`")
            start = stripped.find('{')
            end = stripped.rfind('}')
            if start != -1 and end != -1 and end > start:
                reply = stripped[start:end + 1]

        # Extract JSON (ignore any trailing token outside braces)
        json_part = reply
        if not (reply.startswith("{") and reply.endswith("}")):
            start = reply.find('{')
            end = reply.rfind('}')
            if start != -1 and end != -1 and end > start:
                json_part = reply[start:end + 1]

        parsed = None
        try:
            parsed = json.loads(json_part)
        except Exception:
            print("⚠️ Could not parse model JSON. Raw reply shown:")
            print(reply)
            continue

        # Update state only if schema looks correct
        if "formalized" in parsed and "followup" in parsed:
            formalized_state = parsed
        else:
            print("⚠️ Missing expected keys; keeping previous state.")
            print(reply)
            continue

        # Pretty print structured part
        fz = formalized_state.get("formalized", {})
        def fmt_field(name):
            field = fz.get(name, {"value": "", "score": 0})
            return f"{name}: {field.get('value','')} (score: {field.get('score',0)})"
        print("\n📋 Formalized:")
        print("\n".join([
            fmt_field("Symptom"),
            fmt_field("ErrorMessage"),
            fmt_field("Context"),
            fmt_field("StepsTried"),
        ]))

        followup = (formalized_state.get("followup") or "").strip()
        print("\n" + (followup if followup else "(no follow-up returned)"))

        # Detect readiness token
        if "[###ready###]" in followup or "[###ready###]" in reply:
            print("\n✅ Readiness token received. Exiting.")
            break


    await client.close()
    chunks = RAG.Search(repaly)

    recommandations = agent2.process(chunks)
    print("\n💡 Recommendations:");
    askforconfirmation();




if __name__ == "__main__":
    asyncio.run(main())