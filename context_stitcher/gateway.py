import uuid
import os
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional

from context_stitcher.stitcher import StitchingNeedle, SimulatedEngine
from context_stitcher.secure_gate import SecureGate

app = FastAPI(
    title="Context-Stitcher: Zero-Copy Context Bridging Gateway",
    description="MVP API Gateway for multi-agent KV Cache memory sharing.",
    version="0.1.0"
)

# Enable CORS for the local developer dashboard
# Use ALLOWED_ORIGINS environment variable (comma-separated) to restrict origins in production.
# Default to the local dashboard only to avoid exposing the API to arbitrary origins.
allowed_origins_env = os.getenv("ALLOWED_ORIGINS", "")
if allowed_origins_env:
    allow_origins = [o.strip() for o in allowed_origins_env.split(",") if o.strip()]
else:
    # Default to local dashboard origin; override in production via ALLOWED_ORIGINS
    allow_origins = ["http://localhost:8000"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global instances
block_manager = StitchingNeedle(num_blocks=256, num_layers=4, num_heads=4, block_size=16, head_dim=32)
secure_gate = SecureGate()
engine = SimulatedEngine(block_manager, secure_gate)

# Cumulative gateway metrics tracker
gateway_stats = {
    "total_requests": 0,
    "total_prefill_time_saved_ms": 0,
    "total_prefill_time_spent_ms": 0,
    "total_tokens_skipped": 0,
    "total_tokens_prefilled": 0,
}

# Request & Response Pydantic Schemas
class Message(BaseModel):
    role: str
    content: str

class ChatCompletionRequest(BaseModel):
    model: str = "context-stitcher-sim"
    messages: List[Message]
    agent_id: str = Field(..., description="Unique ID of the requesting Agent (e.g. AgentLegal, AgentFinance)")
    session_id: Optional[str] = Field(None, description="Optional custom session ID. If not provided, one will be generated.")
    max_tokens: Optional[int] = 30

class PolicyRequest(BaseModel):
    owner_agent: str
    allowed_reader: str

@app.post("/v1/chat/completions")
async def chat_completions(req: ChatCompletionRequest):
    global gateway_stats
    
    prompt = "\n".join([f"{msg.role}: {msg.content}" for msg in req.messages])
    session_id = req.session_id or f"sess_{uuid.uuid4().hex[:8]}"
    
    if session_id in block_manager.sessions:
        block_manager.free_session(session_id)
        
    try:
        result = engine.generate(
            session_id=session_id,
            agent_id=req.agent_id,
            prompt=prompt,
            max_new_tokens=req.max_tokens or 30
        )
        
        gateway_stats["total_requests"] += 1
        gateway_stats["total_prefill_time_saved_ms"] += result["prefill_time_saved_ms"]
        gateway_stats["total_prefill_time_spent_ms"] += result["prefill_time_ms"]
        gateway_stats["total_tokens_skipped"] += result["skipped_tokens"]
        gateway_stats["total_tokens_prefilled"] += result["prefilled_tokens"]
        
        return {
            "id": f"chatcmpl-{session_id}",
            "object": "chat.completion",
            "model": req.model,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": result["generated_text"]
                    },
                    "finish_reason": "stop"
                }
            ],
            "usage": {
                "prompt_tokens": result["prompt_tokens"],
                "completion_tokens": result["generated_tokens"],
                "total_tokens": result["prompt_tokens"] + result["generated_tokens"]
            },
            "stitcher_metrics": {
                "session_id": result["session_id"],
                "agent_id": result["agent_id"],
                "prefilled_tokens": result["prefilled_tokens"],
                "skipped_tokens": result["skipped_tokens"],
                "stitched_blocks": result["stitched_blocks"],
                "security_violations": result["security_violations"],
                "prefill_time_ms": result["prefill_time_ms"],
                "prefill_time_saved_ms": result["prefill_time_saved_ms"],
                "decode_time_ms": result["decode_time_ms"],
                "total_time_ms": result["total_time_ms"],
                "logical_blocks": result["logical_blocks"]
            }
        }
    except Exception as e:
        if session_id in block_manager.sessions:
            block_manager.free_session(session_id)
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/metrics")
async def get_metrics():
    bm_status = block_manager.get_status()
    return {
        "block_manager": bm_status,
        "gateway": gateway_stats
    }

@app.get("/blocks")
async def get_blocks():
    blocks_data = []
    for block in block_manager.physical_blocks:
        blocks_data.append({
            "id": block.block_id,
            "ref_count": block.ref_count,
            "fingerprint": block.fingerprint[:8] if block.fingerprint else None,
            "token_count": block.token_count,
            "owner_agent": block.owner_agent
        })
    return blocks_data

@app.get("/policies")
async def get_policies():
    return secure_gate.get_policies()

@app.post("/policy")
async def add_policy(policy: PolicyRequest):
    secure_gate.add_policy(policy.owner_agent, policy.allowed_reader)
    return {"status": "success", "policies": secure_gate.get_policies()}

@app.delete("/policy")
async def remove_policy(policy: PolicyRequest):
    secure_gate.remove_policy(policy.owner_agent, policy.allowed_reader)
    return {"status": "success", "policies": secure_gate.get_policies()}

@app.post("/clear")
async def clear_cache():
    global gateway_stats
    sessions_to_free = list(block_manager.sessions.keys())
    for sess_id in sessions_to_free:
        block_manager.free_session(sess_id)
    gateway_stats = {
        "total_requests": 0,
        "total_prefill_time_saved_ms": 0,
        "total_prefill_time_spent_ms": 0,
        "total_tokens_skipped": 0,
        "total_tokens_prefilled": 0,
    }
    return {"status": "success", "message": "All sessions cleared, statistics reset."}

@app.post("/session/{session_id}/free")
async def free_session_endpoint(session_id: str):
    if session_id in block_manager.sessions:
        block_manager.free_session(session_id)
        return {"status": "success", "message": f"Session {session_id} freed."}
    else:
        raise HTTPException(status_code=404, detail=f"Session {session_id} not found.")
