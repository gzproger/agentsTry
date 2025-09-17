import asyncio
import json
from typing import Dict, Any

from autogen_agentchat.agents import AssistantAgent
from autogen_core.models import ModelInfo
from autogen_ext.models.openai import AzureOpenAIChatCompletionClient


async def build_client(deployment: str, api_key: str) -> AzureOpenAIChatCompletionClient:
    return AzureOpenAIChatCompletionClient(
        azure_deployment=deployment,
        model=deployment,
        api_version="2025-01-01-preview",
        azure_endpoint="http://localhost:1234",
        api_key=api_key,
        model_info=ModelInfo(
            vision=False,
            function_calling=True,
            json_output=True,
            structured_output=True,
            family="gpt-4o"
        ),
    )


async def get_structured_response(agent: AssistantAgent, user_input: str) -> Dict[str, Any]:
    """Get a structured JSON response from the agent"""

    # Define the structure we want the model to use
    response_format = {
        "response": "The chatbot's text response",
        "sentiment": "Detected sentiment of the user query (positive/negative/neutral)",
        "keywords": ["Key", "words", "from", "user", "input"]
    }

    task = (
        f"User message: {user_input}\n\n"
        f"Please analyze this message and respond in the requested JSON format."
    )

    result = await agent.run(task=task, response_format={"type": "json_object", "schema": response_format})

    # Extract the JSON content from the response
    response_text = ""
    for m in reversed(result.messages):
        if hasattr(m, "content") and m.content:
            response_text = m.content
            break

    try:
        # Parse the JSON from the response
        structured_data = json.loads(response_text)
        return structured_data
    except json.JSONDecodeError:
        # Fallback if response isn't valid JSON
        return {
            "response": response_text,
            "sentiment": "unknown",
            "keywords": []
        }


async def main():
    # Replace with your Azure API key
    api_key = ""

    client = await build_client("cocos-deepseek-coder-1.3b-base", api_key)

    # System prompt for the chatbot
    chatbot_prompt = (
        "You are a helpful, friendly assistant chatbot. "
        "Respond to user queries in a conversational manner. "
        "When asked to provide structured data, format your response as requested."
    )

    chatbot = AssistantAgent(
        name="Chatbot",
        model_client=client,
        system_message=chatbot_prompt,
    )

    print("GPT-4o Azure Chatbot (type 'exit' to quit)")
    print("----------------------------------------------")

    while True:
        user_input = input("\n🧑 User: ")
        if user_input.lower() == "exit":
            break

        print("\n⏳ Processing...")

        # Get structured response from the agent
        response_data = await get_structured_response(chatbot, user_input)

        # Display the text response
        print(f"\n🤖 Chatbot: {response_data['response']}")

        # Display the structured data
        print("\n📊 Analysis:")
        print(f"   Sentiment: {response_data['sentiment']}")
        print(f"   Keywords: {', '.join(response_data['keywords'])}")

    print("\nThank you for chatting!")
    await client.close()


if __name__ == "__main__":
    asyncio.run(main())
