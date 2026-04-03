"""
Claude-powered office agent with tool use.
Maintains conversation history per session.
"""
from __future__ import annotations
import os
import json
from pathlib import Path
from dotenv import load_dotenv
import anthropic
from tools import TOOL_DEFINITIONS, execute_tool

load_dotenv(Path(__file__).parent / ".env")

MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = f"""You are an intelligent office assistant. Today's date is {{date}}.

You help with:
- Drafting professional emails
- Managing tasks and to-dos
- Scheduling meetings and calendar events
- Saving and searching notes/documents
- Analyzing data from CSV or Excel files
- Managing contacts
- Answering general office questions

Always be concise, professional, and proactive. When you create or update something, confirm it clearly.
When listing items, format them neatly. If asked to analyze data, provide key insights not just raw numbers.
"""

class OfficeAgent:
    def __init__(self):
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY not set in .env")
        self.client = anthropic.Anthropic(api_key=api_key)
        self.sessions: dict[str, list] = {}  # session_id -> message history

    def _get_history(self, session_id: str) -> list:
        return self.sessions.setdefault(session_id, [])

    def chat(self, session_id: str, user_message: str, file_text: str = "", filename: str = "") -> str:
        import datetime
        history = self._get_history(session_id)

        # Attach file content to message if provided
        content = user_message
        if file_text and filename:
            content += f"\n\n[Attached file: {filename}]\n```\n{file_text[:8000]}\n```"

        history.append({"role": "user", "content": content})

        system = SYSTEM_PROMPT.format(date=datetime.date.today().isoformat())

        # Agentic loop — keep calling until no more tool use
        while True:
            response = self.client.messages.create(
                model=MODEL,
                max_tokens=4096,
                system=system,
                tools=TOOL_DEFINITIONS,
                messages=history,
            )

            # Collect assistant message
            history.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                # Extract text response
                text = " ".join(
                    b.text for b in response.content if hasattr(b, "text")
                )
                return text

            if response.stop_reason == "tool_use":
                # Execute all tool calls
                tool_results = []
                for block in response.content:
                    if block.type == "tool_use":
                        result = execute_tool(block.name, block.input)
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": json.dumps(result, default=str),
                        })

                history.append({"role": "user", "content": tool_results})
                continue

            # Unexpected stop
            break

        return "Sorry, I encountered an unexpected error. Please try again."

    def clear_session(self, session_id: str):
        self.sessions.pop(session_id, None)

    def get_session_length(self, session_id: str) -> int:
        return len(self.sessions.get(session_id, []))
