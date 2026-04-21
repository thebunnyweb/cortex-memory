# LangChain Integration

Drop-in replacement for `ConversationBufferMemory` with persistent cross-session storage.

---

## Installation

```bash
pip install 'cortex-memory[local]' langchain anthropic
```

---

## Usage

```python
from langchain.chains import ConversationChain
from langchain_anthropic import ChatAnthropic
from cortex import CortexMemory
from cortex.integrations.langchain import CortexLangChainMemory

memory = CortexMemory(
    user_id="alice",
    storage="local",
    anthropic_api_key="sk-ant-...",
)
lc_memory = CortexLangChainMemory(memory)

llm   = ChatAnthropic(model="claude-opus-4-7")
chain = ConversationChain(llm=llm, memory=lc_memory)

await chain.arun("I'm building a FastAPI service with Redis.")
# Next session — context is remembered
await chain.arun("What should I watch out for with connection pooling?")
```

---

## Custom Chain Integration

For custom chains or LCEL, call the memory methods directly:

```python
async def my_chain(user_input: str, user_id: str) -> str:
    memory  = CortexMemory(user_id=user_id, storage="local", ...)
    context = await memory.get_context(user_input)
    
    system = f"You are a helpful assistant.\n\nUser context:\n{context}"
    
    # ... your LLM call ...
    
    await memory.add([
        {"role": "user",      "content": user_input},
        {"role": "assistant", "content": response},
    ])
    return response
```

---

## CortexLangChainMemory API

```python
lc_memory = CortexLangChainMemory(memory, memory_key="chat_history")

lc_memory.memory_variables          → ["chat_history"]
await lc_memory.load_memory_variables(inputs) → {"chat_history": "..."}
await lc_memory.save_context(inputs, outputs) → None
lc_memory.clear()                    → None
```
