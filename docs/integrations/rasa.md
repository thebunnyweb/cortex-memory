# Rasa Integration

Add persistent memory to a Rasa bot using two custom actions.

---

## Installation

```bash
pip install 'cortex-memory[local]' rasa-sdk
export ANTHROPIC_API_KEY=sk-ant-...
```

---

## How It Works

Rasa actions are synchronous, so the integration uses Cortex's sync wrappers (`add_sync`, `get_context_sync`). Two actions cover the full memory lifecycle:

| Action | When to call | What it does |
|---|---|---|
| `action_load_memory_context` | Start of every turn | Sets `memory_context` slot |
| `action_save_memory` | End of conversation / key exchanges | Saves conversation to memory |

---

## Setup

### 1. Create the actions file

Copy `examples/04_rasa_integration.py` into your project's `actions/` folder, or add the two action classes to your existing `actions.py`.

### 2. Update `domain.yml`

```yaml
slots:
  memory_context:
    type: text
    influence_conversation: false
    mappings:
      - type: custom

actions:
  - action_load_memory_context
  - action_save_memory
```

### 3. Update `rules.yml`

Load memory at the start of every conversation:

```yaml
rules:
  - rule: Load memory context at conversation start
    steps:
      - intent: session_started
      - action: action_load_memory_context

  - rule: Save memory at conversation end
    steps:
      - intent: goodbye
      - action: action_save_memory
      - action: utter_goodbye
```

### 4. Use memory in responses

Reference the `memory_context` slot in your custom actions or response templates:

```python
class ActionGreet(Action):
    def name(self): return "action_greet"
    
    def run(self, dispatcher, tracker, domain):
        context = tracker.get_slot("memory_context")
        if context:
            dispatcher.utter_message(
                text=f"Welcome back! {context}"
            )
        else:
            dispatcher.utter_message(text="Hello! How can I help?")
        return []
```

---

## Full Action Code

```python
import os
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet
from cortex import CortexMemory


def _get_memory(user_id: str) -> CortexMemory:
    return CortexMemory(
        user_id=user_id,
        storage="local",
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
    )


class ActionLoadMemoryContext(Action):
    def name(self): return "action_load_memory_context"

    def run(self, dispatcher, tracker, domain):
        user_id = tracker.sender_id
        query   = tracker.latest_message.get("text", "")
        memory  = _get_memory(user_id)
        context = memory.get_context_sync(query)
        return [SlotSet("memory_context", context)]


class ActionSaveMemory(Action):
    def name(self): return "action_save_memory"

    def run(self, dispatcher, tracker, domain):
        user_id  = tracker.sender_id
        memory   = _get_memory(user_id)
        messages = [
            {
                "role":    "user" if e["event"] == "user" else "assistant",
                "content": e.get("text", ""),
            }
            for e in tracker.events
            if e["event"] in ("user", "bot") and e.get("text")
        ]
        if messages:
            memory.add_sync(messages)
        return []
```

---

## Multi-server Deployment

For Rasa deployments with multiple action server replicas, use Tier 2 (Postgres) to share memory across instances:

```python
def _get_memory(user_id: str) -> CortexMemory:
    return CortexMemory(
        user_id=user_id,
        storage="postgres",
        dsn=os.getenv("CORTEX_POSTGRES_DSN"),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
    )
```
