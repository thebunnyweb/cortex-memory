"""
Cortex Memory — Rasa Integration
==================================

Two custom actions give every Rasa bot persistent memory per user.

IMPORTANT: memory_context is a paragraph of facts — never dump it raw into a
response. Use it to inform an LLM-generated reply or to look up specific values.

Setup:
    pip install 'cortex-memory[local]' rasa-sdk
    export ANTHROPIC_API_KEY=sk-ant-...
"""
import os
from typing import Any, Text, Dict, List

from dotenv import load_dotenv
load_dotenv()

try:
    from rasa_sdk import Action, Tracker
    from rasa_sdk.executor import CollectingDispatcher
    from rasa_sdk.events import SlotSet
    RASA_AVAILABLE = True
except ImportError:
    RASA_AVAILABLE = False
    class Action:  # type: ignore[no-redef]
        def name(self) -> str: ...
    class Tracker:  # type: ignore[no-redef]
        sender_id: str
        latest_message: dict
        events: list
    class CollectingDispatcher:  # type: ignore[no-redef]
        def utter_message(self, text: str): ...
    def SlotSet(k, v): return {"event": "slot", "name": k, "value": v}

from cortex import CortexMemory
from cortex.core.models import MemoryCategory


def _memory(user_id: str) -> CortexMemory:
    return CortexMemory(
        user_id=user_id,
        storage="local",
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
    )


class ActionLoadMemoryContext(Action):
    """
    Populates the memory_context slot before any LLM-powered response.

    domain.yml:
        slots:
          memory_context:
            type: text
            mappings: []
    """

    def name(self) -> Text:
        return "action_load_memory_context"

    def run(self, dispatcher, tracker, domain):
        mem     = _memory(tracker.sender_id)
        query   = tracker.latest_message.get("text", "")
        context = mem.get_context_sync(query)
        return [SlotSet("memory_context", context)]


class ActionSaveMemory(Action):
    """Saves the current session's conversation to Cortex Memory."""

    def name(self) -> Text:
        return "action_save_memory"

    def run(self, dispatcher, tracker, domain):
        mem = _memory(tracker.sender_id)
        messages = [
            {"role": "user" if e["event"] == "user" else "assistant",
             "content": e.get("text", "")}
            for e in tracker.events
            if e["event"] in ("user", "bot") and e.get("text")
        ]
        if messages:
            mem.add_sync(messages)
        return []


class ActionPersonalizedGreet(Action):
    """
    Example of how to use memory context correctly.

    WRONG:  f"Welcome back! {context}"
            → "Welcome back! Alice is a Python engineer building fraud detection..."
            That reads like a database dump, not a greeting.

    RIGHT:  Use context to inform an LLM-generated reply, or extract
            a specific field (like name) and use that.
    """

    def name(self) -> Text:
        return "action_personalized_greet"

    def run(self, dispatcher, tracker, domain):
        import anthropic

        mem     = _memory(tracker.sender_id)
        profile = mem.get_profile_sync()

        if not profile.memories:
            # First-time user — no memory yet
            dispatcher.utter_message(text="Hello! How can I help you today?")
            return []

        # Find the user's name if we know it
        identity_memories = profile.by_category(MemoryCategory.IDENTITY)
        context           = mem.get_context_sync("greeting, who is this user")

        # Use the LLM to generate a natural greeting — don't dump context raw
        client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",  # fast + cheap for greeting generation
            max_tokens=80,
            system=(
                f"You are a friendly assistant. What you know about the user:\n{context}\n\n"
                "Generate a single warm, natural welcome-back greeting. "
                "If you know their name, use it. Keep it brief. "
                "Do NOT mention technical details in the greeting."
            ),
            messages=[{"role": "user", "content": "greet"}],
        )
        greeting = response.content[0].text.strip()
        dispatcher.utter_message(text=greeting)
        return []


# ── Standalone demo ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    import anthropic

    print("Rasa integration demo (sync API)\n")

    mem = _memory("rasa_demo_user")
    import asyncio; asyncio.run(mem.clear())

    # Simulate a session being saved
    messages = [
        {"role": "user",      "content": "Hi, I'm Carol. I need to book a flight to Paris next Friday from Heathrow."},
        {"role": "assistant", "content": "Sure! Do you have a seat preference?"},
        {"role": "user",      "content": "Window seat please, and I always fly economy."},
        {"role": "assistant", "content": "Got it — Heathrow to Paris CDG, economy, window seat."},
    ]
    result = mem.add_sync(messages)
    print(f"Saved {len(result.memories)} memories")
    for m in result.memories:
        print(f"  [{m['category']}] {m['content']}")

    # Show what context looks like — a paragraph, NOT something to paste into text
    context = mem.get_context_sync("booking a flight")
    print(f"\nContext paragraph (for LLM input, not raw display):\n  {context}\n")

    # Show correct usage: use context to generate a greeting via LLM
    print("LLM-generated personalized greeting:")
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=80,
        system=(
            f"You know this about the user: {context}\n"
            "Write one brief, warm welcome-back greeting. "
            "Use their name if you know it. No technical details."
        ),
        messages=[{"role": "user", "content": "greet"}],
    )
    print(f"  {response.content[0].text.strip()}")
