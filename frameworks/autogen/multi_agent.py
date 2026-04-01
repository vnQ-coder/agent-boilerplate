"""
AutoGen (AG2) — Best for: conversational multi-agent collaboration, debate patterns.

Key strengths:
- Natural conversation between agents
- Strong code execution + review loops
- Nested conversations (agents spawning sub-agents)
- Human-in-the-loop at any point
"""
import os
from dotenv import load_dotenv
import autogen

load_dotenv()

# ── LLM config ────────────────────────────────────────────────────────────────
claude_config = {
    "config_list": [
        {
            "model": "claude-opus-4-6",
            "api_key": os.environ["ANTHROPIC_API_KEY"],
            "api_type": "anthropic",
        }
    ],
    "temperature": 0.1,
    "timeout": 120,
}

gpt_config = {
    "config_list": [
        {
            "model": "gpt-4o",
            "api_key": os.environ["OPENAI_API_KEY"],
        }
    ],
    "temperature": 0.1,
    "timeout": 120,
}


# ── Agents ────────────────────────────────────────────────────────────────────
user_proxy = autogen.UserProxyAgent(
    name="UserProxy",
    system_message="A human proxy that can execute code and provide feedback.",
    human_input_mode="NEVER",          # NEVER | ALWAYS | TERMINATE
    code_execution_config={
        "work_dir": "/tmp/autogen",
        "use_docker": False,            # set True for production sandboxing
    },
    max_consecutive_auto_reply=10,
    is_termination_msg=lambda x: "TERMINATE" in x.get("content", ""),
)

engineer = autogen.AssistantAgent(
    name="Engineer",
    system_message=(
        "You are a senior software engineer. Write clean Python code to solve tasks. "
        "Always include error handling. End your final message with TERMINATE."
    ),
    llm_config=claude_config,
)

critic = autogen.AssistantAgent(
    name="Critic",
    system_message=(
        "You review code and solutions for correctness, security, and best practices. "
        "Provide specific, actionable feedback. If the solution is good, say LGTM."
    ),
    llm_config=gpt_config,
)

planner = autogen.AssistantAgent(
    name="Planner",
    system_message=(
        "You break complex tasks into clear sub-tasks and assign them to the right agent. "
        "Think step by step before responding."
    ),
    llm_config=claude_config,
)


# ── Group chat (all agents talk together) ─────────────────────────────────────
def run_group_chat(task: str) -> str:
    groupchat = autogen.GroupChat(
        agents=[user_proxy, planner, engineer, critic],
        messages=[],
        max_round=12,
        speaker_selection_method="auto",
    )
    manager = autogen.GroupChatManager(groupchat=groupchat, llm_config=claude_config)
    user_proxy.initiate_chat(manager, message=task)
    return groupchat.messages[-1]["content"]


# ── Two-agent code review loop ────────────────────────────────────────────────
def run_code_review(task: str) -> None:
    """Engineer writes code, critic reviews it in a loop."""
    user_proxy.initiate_chat(engineer, message=task)


if __name__ == "__main__":
    run_group_chat(
        "Build a Python function that fetches the top 5 GitHub repos by stars "
        "for a given language using the GitHub API. Include tests."
    )
