from typing import Any, Dict, List, Optional
import requests

try:
    from langchain_core.callbacks import BaseCallbackHandler
    from langchain_core.outputs import LLMResult
except ImportError:
    # Fallback structure if langchain is not yet loaded in environment
    class BaseCallbackHandler:
        pass
    class LLMResult:
        pass

class ContextStitcherCallbackHandler(BaseCallbackHandler):
    """
    A LangChain callback handler to monitor, intercept, and report Context-Stitcher metrics.
    Prints information about skipped tokens, physical blocks stitched, and latency saved.
    """
    def __init__(self):
        super().__init__()
        self.last_metrics = {}

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        """Runs when LLM finishes running."""
        for generation_list in response.generations:
            for generation in generation_list:
                # Retrieve custom metrics if they were injected into the response metadata
                info = getattr(generation, "generation_info", {}) or {}
                stitcher_metrics = info.get("stitcher_metrics", None)
                if stitcher_metrics:
                    self.last_metrics = stitcher_metrics
                    print("\n[Context-Stitcher Callback Interceptor]")
                    print(f"  Session ID:      {stitcher_metrics.get('session_id')}")
                    print(f"  Agent ID:        {stitcher_metrics.get('agent_id')}")
                    print(f"  Stitched Blocks: {stitcher_metrics.get('stitched_blocks')} blocks stitched via memory pointer")
                    print(f"  Skipped Tokens:  {stitcher_metrics.get('skipped_tokens')} tokens (Zero-Prefill)")
                    print(f"  Prefill Saved:   {stitcher_metrics.get('prefill_time_saved_ms')} ms")
                    print(f"  Security Alarms: {stitcher_metrics.get('security_violations')} violations intercepted")
                    print(f"  Physical Blocks: {stitcher_metrics.get('logical_blocks')}")
                    print("-" * 40)

class ChatContextStitcher:
    """
    Minimal LangChain-compatible Chat Model client for Context-Stitcher.
    Routes queries through the Zero-Copy Context Stitching Gateway.
    """
    def __init__(self, api_url: str = "http://localhost:8000/v1/chat/completions", default_agent_id: str = "AgentA"):
        self.api_url = api_url
        self.default_agent_id = default_agent_id

    def invoke(self, prompt: str, agent_id: Optional[str] = None, session_id: Optional[str] = None, max_tokens: int = 30) -> dict:
        payload = {
            "model": "context-stitcher-sim",
            "messages": [{"role": "user", "content": prompt}],
            "agent_id": agent_id or self.default_agent_id,
            "session_id": session_id,
            "max_tokens": max_tokens
        }
        res = requests.post(self.api_url, json=payload)
        res.raise_for_status()
        return res.json()
