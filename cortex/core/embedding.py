from __future__ import annotations

import inspect
from typing import Any, Callable, Optional, Protocol, Union, runtime_checkable


@runtime_checkable
class EmbeddingProvider(Protocol):
    dimensions: int
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


# ── Key / header resolution (static or dynamic) ───────────────────────────────

async def _resolve(value: Any) -> Any:
    """
    Resolve a value that may be:
      - a plain value (str, dict) → returned as-is
      - a sync callable () → str | dict
      - an async callable () → Awaitable[str | dict]

    This is how dynamic API keys work: pass a function that fetches the
    current key from your vault / token service on every call.
    """
    if callable(value):
        result = value()
        if inspect.isawaitable(result):
            return await result
        return result
    return value


# ── Local (zero API calls) ────────────────────────────────────────────────────

class LocalEmbeddingProvider:
    """
    Local embeddings via ChromaDB's bundled all-MiniLM-L6-v2 (onnxruntime).
    No API key. Downloads ~23 MB on first use to ~/.cache/chroma/
    Requires: onnxruntime (installed automatically with chromadb)
    """
    dimensions = 384

    def __init__(self) -> None:
        try:
            from chromadb.utils.embedding_functions import DefaultEmbeddingFunction
            self._ef = DefaultEmbeddingFunction()
        except ImportError:
            raise ImportError("Run: pip install 'cortex-memory[local]'")

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [[float(x) for x in v] for v in self._ef(texts)]


# ── OpenAI ────────────────────────────────────────────────────────────────────

class OpenAIEmbeddingProvider:
    """
    Embeddings via OpenAI or any OpenAI-compatible endpoint.

    api_key accepts:
      - str                 — static key
      - () -> str           — sync function, called fresh on every request
      - async () -> str     — async function, called fresh on every request

    Enterprise auth:
        # Azure OpenAI
        from openai import AsyncAzureOpenAI
        OpenAIEmbeddingProvider(client=AsyncAzureOpenAI(...))

        # Dynamic key (token service / vault)
        OpenAIEmbeddingProvider(api_key=lambda: vault.get("embed-key"))

        # Proxy
        OpenAIEmbeddingProvider(base_url="https://proxy.company.com/v1", api_key=get_key)
    """
    dimensions = 1536

    def __init__(
        self,
        api_key:       Union[str, Callable, None] = None,
        model:         str                        = "text-embedding-3-small",
        base_url:      Optional[str]              = None,
        extra_headers: Optional[dict]             = None,
        client:        Any                        = None,
    ) -> None:
        self.model         = model
        self._base_url     = base_url
        self._extra_headers = extra_headers or {}
        self._api_key_fn   = api_key        # may be callable
        self._static_client = client        # pre-configured — skips all key logic

    async def _get_client(self) -> Any:
        if self._static_client is not None:
            return self._static_client
        try:
            from openai import AsyncOpenAI
        except ImportError:
            raise ImportError("Run: pip install openai")
        kw: dict[str, Any] = {}
        key = await _resolve(self._api_key_fn)
        if key:       kw["api_key"]        = key
        if self._base_url:     kw["base_url"]      = self._base_url
        if self._extra_headers: kw["default_headers"] = self._extra_headers
        return AsyncOpenAI(**kw)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        client   = await self._get_client()
        response = await client.embeddings.create(model=self.model, input=texts)
        return [d.embedding for d in response.data]


# ── Custom HTTP (any internal API, dynamic keys) ──────────────────────────────

class CustomHTTPEmbeddingProvider:
    """
    Generic HTTP embedding provider for internal or non-standard APIs.

    Designed for orgs where:
      - The embedding API is internal (not OpenAI / Cohere / Bedrock)
      - The API key is dynamic — generated fresh per request or on a short TTL

    api_key and headers both accept callables (sync or async):
        api_key=lambda: fetch_from_vault("embed-key")
        api_key=token_service.get_token          # sync method
        api_key=async_token_service.get_token    # async method
        headers=lambda: {"Authorization": f"Bearer {get_token()}", "X-Org": "payments"}

    Args:
        url:             Full endpoint URL.
        dimensions:      Output vector size — must match your model.
        api_key:         Static str, sync callable, or async callable → str.
        headers:         Static dict, sync callable, or async callable → dict.
                         Merged on top of the Authorization header from api_key.
                         Use this when your API needs more than just Bearer auth.
        build_request:   (texts: list[str]) -> dict
                         Build the request body. Default: {"input": texts}
        parse_response:  (response_json: dict) -> list[list[float]]
                         Parse the response. Default: OpenAI-compatible shape
                         {"data": [{"embedding": [...]}, ...]}
        method:          HTTP method, default "POST".
        timeout:         Request timeout in seconds, default 30.

    Example — minimal:
        CustomHTTPEmbeddingProvider(
            url="https://embeddings.internal.company.com/v1/embed",
            dimensions=768,
            api_key=lambda: vault.get_secret("embed-api-key"),
        )

    Example — custom request/response shape:
        CustomHTTPEmbeddingProvider(
            url="https://ml-platform.company.com/embed",
            dimensions=512,
            api_key=async_token_fn,
            build_request=lambda texts: {"sentences": texts, "model": "internal-v3"},
            parse_response=lambda r: [item["vector"] for item in r["results"]],
        )

    Example — full header control (multiple auth headers):
        async def get_headers():
            token = await sso.get_token(scope="ml:embed")
            return {
                "Authorization": f"Bearer {token}",
                "X-Org-ID": os.getenv("ORG_ID"),
                "X-Cost-Center": "engineering",
            }

        CustomHTTPEmbeddingProvider(
            url="https://embeddings.company.com/embed",
            dimensions=768,
            headers=get_headers,
        )
    """

    def __init__(
        self,
        url:            str,
        dimensions:     int,
        api_key:        Union[str, Callable, None] = None,
        headers:        Union[dict, Callable, None] = None,
        build_request:  Optional[Callable[[list[str]], dict]] = None,
        parse_response: Optional[Callable[[dict], list[list[float]]]] = None,
        method:         str = "POST",
        timeout:        int = 30,
    ) -> None:
        self.dimensions     = dimensions
        self._url           = url
        self._api_key_fn    = api_key
        self._headers_fn    = headers
        self._build_request = build_request
        self._parse_response = parse_response
        self._method        = method
        self._timeout       = timeout

    async def _resolve_headers(self) -> dict:
        headers: dict = {}

        # Resolve api_key → Authorization header
        key = await _resolve(self._api_key_fn)
        if key:
            headers["Authorization"] = f"Bearer {key}"

        # Resolve extra headers (may override Authorization if headers_fn sets it)
        if self._headers_fn is not None:
            extra = await _resolve(self._headers_fn)
            headers.update(extra)

        headers.setdefault("Content-Type", "application/json")
        return headers

    def _default_build(self, texts: list[str]) -> dict:
        return {"input": texts}

    def _default_parse(self, response: dict) -> list[list[float]]:
        # OpenAI-compatible: {"data": [{"embedding": [...]}, ...]}
        if "data" in response:
            return [item["embedding"] for item in response["data"]]
        # Flat list of vectors: {"embeddings": [[...], ...]}
        if "embeddings" in response:
            return response["embeddings"]
        # Single list of vectors at root
        if isinstance(response, list):
            return response
        raise ValueError(
            f"Cannot parse embedding response. "
            f"Got keys: {list(response.keys())}. "
            f"Pass a custom parse_response= function."
        )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        try:
            import httpx
        except ImportError:
            raise ImportError("Run: pip install httpx")

        headers = await self._resolve_headers()
        body    = (self._build_request or self._default_build)(texts)

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.request(
                method=self._method,
                url=self._url,
                headers=headers,
                json=body,
            )
            response.raise_for_status()

        return (self._parse_response or self._default_parse)(response.json())


# ── Cohere ────────────────────────────────────────────────────────────────────

class CohereEmbeddingProvider:
    """
    Embeddings via Cohere.

    api_key accepts static str or callable (sync/async) for dynamic keys.
    """
    dimensions = 1024

    def __init__(
        self,
        api_key:    Union[str, Callable, None] = None,
        model:      str                        = "embed-english-v3.0",
        input_type: str                        = "search_document",
        client:     Any                        = None,
    ) -> None:
        self.model       = model
        self.input_type  = input_type
        self._api_key_fn = api_key
        self._static_client = client

    async def _get_client(self) -> Any:
        if self._static_client is not None:
            return self._static_client
        try:
            import cohere
        except ImportError:
            raise ImportError("Run: pip install cohere")
        key = await _resolve(self._api_key_fn)
        return cohere.AsyncClient(key or "")

    async def embed(self, texts: list[str]) -> list[list[float]]:
        client   = await self._get_client()
        response = await client.embed(
            texts=texts,
            model=self.model,
            input_type=self.input_type,
        )
        return [list(v) for v in response.embeddings]


# ── AWS Bedrock ───────────────────────────────────────────────────────────────

class BedrockEmbeddingProvider:
    """
    Embeddings via AWS Bedrock. Uses IAM credentials — no API key needed.
    Requires: pip install boto3
    """
    dimensions = 1536

    def __init__(
        self,
        model:      str           = "amazon.titan-embed-text-v1",
        aws_region: Optional[str] = None,
        client:     Any           = None,
    ) -> None:
        self.model = model
        if client is not None:
            self._client = client
        else:
            try:
                import boto3
            except ImportError:
                raise ImportError("Run: pip install boto3")
            kw: dict[str, Any] = {"service_name": "bedrock-runtime"}
            if aws_region:
                kw["region_name"] = aws_region
            self._client = boto3.client(**kw)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        import json, asyncio
        from functools import partial

        loop = asyncio.get_event_loop()

        async def _one(text: str) -> list[float]:
            body     = json.dumps({"inputText": text})
            response = await loop.run_in_executor(
                None,
                partial(
                    self._client.invoke_model,
                    modelId=self._model,
                    body=body,
                    contentType="application/json",
                    accept="application/json",
                ),
            )
            return json.loads(response["body"].read())["embedding"]

        return await asyncio.gather(*[_one(t) for t in texts])
