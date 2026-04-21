"""
Cortex Memory — REST API Client
================================

Tests the full HTTP API end-to-end.

Setup:
    pip install 'cortex-memory[server]' httpx
    export ANTHROPIC_API_KEY=sk-ant-...

Run in terminal 1 (start the server):
    cortex-server
    # or: python -m cortex.server.app

Run in terminal 2 (this script):
    python examples/03_rest_api_client.py
"""
import asyncio
import httpx

BASE   = "http://localhost:8765"
USER   = "carol"


async def main():
    async with httpx.AsyncClient(base_url=BASE, timeout=60) as c:

        print("=" * 52)
        print("  CORTEX MEMORY  —  REST API CLIENT DEMO")
        print("=" * 52)

        # ── Health ────────────────────────────────────────────
        r = await c.get("/health")
        print(f"\n[Health]  {r.json()}")

        # ── Clear previous state ──────────────────────────────
        await c.delete(f"/v1/memory/{USER}")
        print(f"[Clear]   Previous memories for '{USER}' removed")

        # ── Ingest ────────────────────────────────────────────
        print(f"\n[Ingest]  Adding conversation for '{USER}'...")
        r = await c.post("/v1/memory/ingest", json={
            "user_id":  USER,
            "messages": [
                {"role": "user",      "content": "I'm Carol, a DevOps engineer. I work with Kubernetes and Terraform daily."},
                {"role": "assistant", "content": "Great stack! What are you deploying?"},
                {"role": "user",      "content": "A microservices platform for a SaaS product. I hate clicking in cloud consoles — everything must be infrastructure-as-code."},
                {"role": "assistant", "content": "Understood — code over clicks, always."},
            ],
        })
        data = r.json()
        print(f"  Memories extracted : {data['memories_extracted']}")
        print(f"  Summary            : {data['summary']}")

        # ── Search ────────────────────────────────────────────
        print(f"\n[Search]  'what tools does this user prefer?'")
        r = await c.post("/v1/memory/search", json={
            "user_id": USER,
            "query":   "what tools does this user prefer?",
            "limit":   5,
        })
        for item in r.json()["results"]:
            m = item["memory"]
            print(f"  [{m['category']:12s}]  {m['content']}  (score: {item['score']:.2f})")

        # ── Context ───────────────────────────────────────────
        print(f"\n[Context]  For query: 'How should I deploy my new service?'")
        r = await c.post("/v1/memory/context", json={
            "user_id": USER,
            "query":   "How should I deploy my new service?",
        })
        print(f"  {r.json()['context']}")

        # ── Profile ───────────────────────────────────────────
        print(f"\n[Profile]  Full memory profile for '{USER}':")
        r = await c.get(f"/v1/memory/{USER}/profile")
        for mem in r.json()["memories"]:
            print(f"  [{mem['category']:12s}]  {mem['content']}")

        print("\n" + "=" * 52)


if __name__ == "__main__":
    asyncio.run(main())
