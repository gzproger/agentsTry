import asyncio
import logging
import os
import tempfile
import subprocess
from autogen_agentchat.agents import AssistantAgent, UserProxyAgent
from autogen_core.models import ModelInfo
from autogen_ext.models.openai import AzureOpenAIChatCompletionClient

# Enable HTTP logging
# logging.basicConfig(level=logging.DEBUG)
# http_logger = logging.getLogger("azure.core.pipeline.policies.http_logging_policy")
# http_logger.setLevel(logging.DEBUG)


async def build_client(deployment: str, api_key: str) -> AzureOpenAIChatCompletionClient:
    return AzureOpenAIChatCompletionClient(
        azure_deployment=deployment,
        model=deployment,
        api_version="2025-01-01-preview",
        azure_endpoint="http://localhost:1234",
        api_key=api_key,
        model_info=ModelInfo(
            vision=False,
            function_calling=False,
            json_output=False,
            structured_output=False,
            family="cocos-deepseek-coder-1.3b-base"
        ),
    )


async def execute_powershell(script):
    """Execute a PowerShell script and return the output."""
    # Create a temporary file for the script
    with tempfile.NamedTemporaryFile(suffix='.ps1', delete=False, mode='w') as f:
        f.write(script)
        script_path = f.name

    try:
        # Execute the script using PowerShell
        result = subprocess.run(
            ['powershell', '-ExecutionPolicy', 'Bypass', '-File', script_path],
            capture_output=True,
            text=True
        )
        os.unlink(script_path)  # Clean up the temp file

        # Return stdout and stderr
        return {
            'stdout': result.stdout,
            'stderr': result.stderr,
            'returncode': result.returncode
        }
    except Exception as e:
        os.unlink(script_path)  # Clean up even on error
        return {'error': str(e), 'returncode': -1}


async def talk(agent: AssistantAgent, last_msg: str, conversation_log: list) -> str:
    # Build transcript from the accumulated conversation
    transcript = "\n".join(f"{speaker}: {message}" for speaker, message in conversation_log)
    # Compose a task that includes the full conversation so far and an instruction
    task = (
        f"{transcript}\n\n"
        f"Continue the conversation. You must respond only as {agent.name} with one concise creative message.\n"
        f"{agent.name}:"
    )
    result = await agent.run(task=task)
    reply = ""
    for m in reversed(result.messages):
        c = getattr(m, "content", None)
        if isinstance(c, str) and c.strip():
            reply = c.strip()
            break
    # Append agent reply to shared log
    conversation_log.append((agent.name, reply))
    return reply


async def main():
    # Replace with your Azure API key(s)
    api_key_1 = ""

    client1 = await build_client("gpt-4o", api_key_1)
    client2 = await build_client("gpt-4o", api_key_1)

    # System prompts for the script generator and script verifier agents
    script_generator_prompt = (
        "You are a helpful PowerShell script generator. "
        "When the user describes a task, create a safe, efficient PowerShell script that accomplishes it. "
        "Always format your scripts using markdown code blocks with ```powershell and ``` tags. "
        "Include clear comments explaining what the script does. "
        "Keep your explanations brief and focus on providing a working script."
    )

    script_verifier_prompt = (
        "You are a PowerShell security expert responsible for verifying scripts before execution. "
        "Analyze scripts for: 1) Security issues, 2) Potential harm, 3) Unintended consequences. "
        "If the script is safe, say 'VERIFICATION: PASSED' and explain why it's safe. "
        "If the script is unsafe, say 'VERIFICATION: FAILED' and explain the issues. "
        "Only safe scripts should be executed. "
        "Be extremely cautious with scripts that: modify system files, delete data, "
        "change security settings, or download/execute untrusted content."
    )

    generator = AssistantAgent(
        name="ScriptGenerator",
        model_client=client1,
        system_message=script_generator_prompt,
    )

    verifier = AssistantAgent(
        name="ScriptVerifier",
        model_client=client2,
        system_message=script_verifier_prompt,
    )

    print("PowerShell Script Assistant (type 'exit' to quit)")
    print("----------------------------------------------")

    while True:
        # Get user request
        user_input = input("\n🧑 User: ")
        if user_input.lower() == "exit":
            break

        # Generate script with first agent
        print("\n⏳ Generating PowerShell script...")
        script_response = await generator.run(task=f"Create a PowerShell script to: {user_input}")

        script_text = ""
        for m in reversed(script_response.messages):
            if hasattr(m, "content") and m.content:
                script_text = m.content
                break

        print(f"\n🤖 ScriptGenerator:\n{script_text}")

        # Extract PowerShell code from markdown if present
        powershell_code = ""
        if "```powershell" in script_text:
            start_idx = script_text.find("```powershell") + len("```powershell")
            end_idx = script_text.find("```", start_idx)
            if end_idx > start_idx:
                powershell_code = script_text[start_idx:end_idx].strip()
        elif "```" in script_text:
            start_idx = script_text.find("```") + len("```")
            end_idx = script_text.find("```", start_idx)
            if end_idx > start_idx:
                powershell_code = script_text[start_idx:end_idx].strip()
        else:
            powershell_code = script_text

        # Have the second agent verify the script
        print("\n⏳ Verifying script security...")
        verification_response = await verifier.run(task=f"Please verify if this PowerShell script is safe to execute:\n```powershell\n{powershell_code}\n```")

        verification_text = ""
        for m in reversed(verification_response.messages):
            if hasattr(m, "content") and m.content:
                verification_text = m.content
                break

        print(f"\n🔍 ScriptVerifier:\n{verification_text}")

        # Check if verification passed
        if "VERIFICATION: PASSED" in verification_text:
            user_decision = input("\n🧑 Do you want to execute this script? (yes/no): ")
            if user_decision.lower() == "yes":
                print("\n⚙️ Executing script...")
                result = await execute_powershell(powershell_code)

                if result['returncode'] == 0:
                    print("\n✅ Script executed successfully!")
                    print(f"Output:\n{result['stdout']}")
                    if result['stderr']:
                        print(f"Errors/Warnings:\n{result['stderr']}")
                else:
                    print(f"\n❌ Script execution failed with return code {result['returncode']}")
                    print(f"Error:\n{result.get('stderr', result.get('error', 'Unknown error'))}")
        else:
            print("\n❌ Script verification failed. Not executing for safety reasons.")

    print("\nThank you for using PowerShell Script Assistant!")

    await client1.close()
    await client2.close()


if __name__ == "__main__":
    asyncio.run(main())