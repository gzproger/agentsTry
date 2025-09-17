import asyncio
import logging
import os
import tempfile
import subprocess
from autogen_agentchat.agents import AssistantAgent, UserProxyAgent
from autogen_core.models import ModelInfo
from autogen_ext.models.openai import OpenAIChatCompletionClient

# Enable HTTP logging
# logging.basicConfig(level=logging.DEBUG)
# http_logger = logging.getLogger("azure.core.pipeline.policies.http_logging_policy")
# http_logger.setLevel(logging.DEBUG)

# Hardcoded configuration (adjust as needed)
baseUrl = "http://localhost:1234/v1"  # updated: LM Studio uses /v1 prefix
modelName = "cocos-deepseek-coder-1.3b-base"
apiKey = "sk-local"  # placeholder
# (Removed OPENAI_BASE_URL variable)


async def buildClient(model: str) -> OpenAIChatCompletionClient:
    return OpenAIChatCompletionClient(
        model=model,
        api_key=apiKey,
        base_url=baseUrl,  # now includes /v1
        model_info=ModelInfo(
            vision=False,
            function_calling=False,
            json_output=False,
            structured_output=False,
            family=model,
        ),
    )


async def executePowershell(script):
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
    client1 = await buildClient("openai/gpt-oss-20b")
    client2 = await buildClient("openai/gpt-oss-20b")

    # System prompts for the script generator and script verifier agents
    scriptGeneratorPrompt = (
        "ROLE: You generate ONLY PowerShell scripts.\n"
        "REQUIREMENTS:\n"
        "1. Output MUST be a valid PowerShell script as plain text ONLY.\n"
        "2. Do NOT wrap the script in markdown, backticks, or any fencing.\n"
        "3. Do NOT include explanations, commentary, prose, or summaries outside of PowerShell comments.\n"
        "4. Start with a single comment line briefly stating the purpose.\n"
        "5. Use safe defaults; never perform destructive actions without explicit user request.\n"
        "6. If the user request is unsafe or cannot be fulfilled safely, output exactly ONE comment line explaining why (no code).\n"
        "7. Inline comments are allowed, but no trailing narrative after the script.\n"
        "8. Do NOT output placeholders like <value>; prefer sensible defaults or clearly commented variables.\n"
        "OUTPUT POLICY: The entire response MUST be directly executable in PowerShell without editing.\n"
    )

    scriptVerifierPrompt = (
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
        system_message=scriptGeneratorPrompt,
    )

    verifier = AssistantAgent(
        name="ScriptVerifier",
        model_client=client2,
        system_message=scriptVerifierPrompt,
    )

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

        # NEW: print the raw PowerShell code that will be verified
        print("\n[Raw PowerShell Script Candidate]\n" + powershell_code)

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
                result = await executePowershell(powershell_code)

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