from __future__ import annotations

import json
from typing import Any, Optional, Protocol, runtime_checkable


@runtime_checkable
class LLMProvider(Protocol):
    async def extract(self, conversation: list[dict[str, str]]) -> dict[str, Any]: ...
    async def synthesize(self, query: str, memories_text: str) -> str: ...


# ── Extraction tool schema (shared) ──────────────────────────────────────────

_EXTRACT_TOOL = {
    "name": "save_memories",
    "description": "Save extracted memories from the conversation",
    "input_schema": {
        "type": "object",
        "properties": {
            "memories": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "content": {
                            "type": "string",
                            "description": "Clear, self-contained statement of the memory",
                        },
                        "category": {
                            "type": "string",
                            "enum": ["identity", "preference", "goal", "fact", "episode"],
                        },
                        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    },
                    "required": ["content", "category", "confidence"],
                },
            },
            "summary": {
                "type": "string",
                "description": "One sentence summary of this conversation",
            },
        },
        "required": ["memories", "summary"],
    },
}

_EXTRACT_PROMPT = (
    "Analyze this conversation and extract information worth remembering "
    "long-term about the user.\n\n"
    "Categories:\n"
    "- identity: who they are, role, background, name\n"
    "- preference: communication style, technical choices, how they like things done\n"
    "- goal: what they're trying to achieve, active projects\n"
    "- fact: important facts they've shared\n"
    "- episode: significant events or outcomes from this session\n\n"
    "Skip small talk, pleasantries, and temporary states. "
    "Only extract facts that will still be useful 6 months from now.\n\n"
    "Conversation:\n{conv_text}"
)


class AnthropicProvider:
    """
    Extraction + synthesis via Anthropic Claude.

    Enterprise auth options:
        # 1. API key (default)
        AnthropicProvider(api_key="sk-ant-...")

        # 2. Custom base URL (enterprise proxy / gateway)
        AnthropicProvider(api_key="...", base_url="https://proxy.company.com")

        # 3. Pre-configured client (full control — Bedrock, proxy, SSO)
        import anthropic
        bedrock = anthropic.AsyncAnthropicBedrock(aws_region="us-east-1")
        AnthropicProvider(client=bedrock, model="anthropic.claude-3-5-sonnet-20241022-v2:0")
    """

    def __init__(
        self,
        api_key:  Optional[str] = None,
        model:    str           = "claude-opus-4-7",
        base_url: Optional[str] = None,
        client:   Any           = None,          # pre-configured AsyncAnthropic instance
    ):
        if client is not None:
            self._client = client
        else:
            try:
                import anthropic as _a
            except ImportError:
                raise ImportError("Run: pip install 'cortex-memory[local]'")
            kwargs: dict[str, Any] = {}
            if api_key:
                kwargs["api_key"] = api_key
            if base_url:
                kwargs["base_url"] = base_url
            self._client = _a.AsyncAnthropic(**kwargs)

        self.model = model

    async def extract(self, conversation: list[dict[str, str]]) -> dict[str, Any]:
        conv_text = "\n".join(
            f"{m['role'].upper()}: {m['content']}" for m in conversation
        )
        response = await self._client.messages.create(
            model=self.model,
            max_tokens=1024,
            tools=[_EXTRACT_TOOL],
            tool_choice={"type": "tool", "name": "save_memories"},
            messages=[{
                "role": "user",
                "content": _EXTRACT_PROMPT.format(conv_text=conv_text),
            }],
        )
        for block in response.content:
            if block.type == "tool_use" and block.name == "save_memories":
                return block.input  # type: ignore[return-value]
        return {"memories": [], "summary": ""}

    async def synthesize(self, query: str, memories_text: str) -> str:
        response = await self._client.messages.create(
            model=self.model,
            max_tokens=256,
            messages=[{
                "role": "user",
                "content": (
                    "Given these memories about a user, write a concise context note "
                    "(2-3 sentences max) that is relevant to their current query.\n\n"
                    f"Current query: {query}\n\n"
                    f"User memories:\n{memories_text}\n\n"
                    "Write only the context note. Be specific and natural."
                ),
            }],
        )
        return response.content[0].text.strip()


class OpenAIProvider:
    """
    Extraction + synthesis via OpenAI (or any OpenAI-compatible endpoint).

    Enterprise auth options:
        # 1. API key (default)
        OpenAIProvider(api_key="sk-...")

        # 2. Azure OpenAI
        OpenAIProvider(
            api_key="your-azure-key",
            base_url="https://your-resource.openai.azure.com/openai/deployments/gpt-4o",
            extra_headers={"api-version": "2024-02-01"},
        )

        # 3. OpenAI-compatible proxy (LiteLLM, Portkey, Helicone)
        OpenAIProvider(api_key="...", base_url="https://proxy.company.com/v1")

        # 4. Pre-configured client (full control)
        from openai import AsyncAzureOpenAI
        azure_client = AsyncAzureOpenAI(azure_endpoint="...", api_version="...")
        OpenAIProvider(client=azure_client, model="gpt-4o")
    """

    def __init__(
        self,
        api_key:       Optional[str]       = None,
        model:         str                 = "gpt-4o",
        base_url:      Optional[str]       = None,
        extra_headers: Optional[dict]      = None,
        client:        Any                 = None,   # pre-configured AsyncOpenAI
    ):
        if client is not None:
            self._client = client
        else:
            try:
                from openai import AsyncOpenAI
            except ImportError:
                raise ImportError("Run: pip install 'cortex-memory[openai]'")
            kwargs: dict[str, Any] = {}
            if api_key:
                kwargs["api_key"] = api_key
            if base_url:
                kwargs["base_url"] = base_url
            if extra_headers:
                kwargs["default_headers"] = extra_headers
            self._client = AsyncOpenAI(**kwargs)

        self.model = model

    async def extract(self, conversation: list[dict[str, str]]) -> dict[str, Any]:
        conv_text = "\n".join(
            f"{m['role'].upper()}: {m['content']}" for m in conversation
        )
        response = await self._client.chat.completions.create(
            model=self.model,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a memory extraction system. Return JSON:\n"
                        '{"memories": [{"content": "...", '
                        '"category": "identity|preference|goal|fact|episode", '
                        '"confidence": 0.0-1.0}], "summary": "one sentence"}\n'
                        "Extract only facts useful 6 months from now. Skip small talk."
                    ),
                },
                {"role": "user", "content": f"Extract memories:\n{conv_text}"},
            ],
        )
        return json.loads(response.choices[0].message.content)  # type: ignore[arg-type]

    async def synthesize(self, query: str, memories_text: str) -> str:
        response = await self._client.chat.completions.create(
            model=self.model,
            max_tokens=200,
            messages=[
                {
                    "role": "system",
                    "content": "Write a 2-3 sentence context note from user memories relevant to their query.",
                },
                {"role": "user", "content": f"Query: {query}\n\nMemories:\n{memories_text}"},
            ],
        )
        return response.choices[0].message.content.strip()  # type: ignore[union-attr]


class BedrockProvider(AnthropicProvider):
    """
    Shortcut for AWS Bedrock — no API key needed, uses IAM credentials.

    Requires: pip install anthropic[bedrock]

    Usage:
        memory = CortexMemory(
            user_id="alice",
            llm=BedrockProvider(aws_region="us-east-1"),
            ...
        )
    """

    def __init__(
        self,
        model:      str           = "anthropic.claude-3-5-sonnet-20241022-v2:0",
        aws_region: Optional[str] = None,
    ):
        try:
            import anthropic as _a
        except ImportError:
            raise ImportError("Run: pip install 'anthropic[bedrock]'")
        kwargs: dict[str, Any] = {}
        if aws_region:
            kwargs["aws_region"] = aws_region
        super().__init__(client=_a.AsyncAnthropicBedrock(**kwargs), model=model)
