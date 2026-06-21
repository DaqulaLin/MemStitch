import time
import torch
import random
import functools
from typing import Optional, List, Tuple, Dict, Any

from context_stitcher.hasher import ContextHasher
from context_stitcher.secure_gate import SecureGate

class PhysicalBlock:
    def __init__(self, block_id: int):
        self.block_id = block_id
        self.ref_count = 0
        self.fingerprint = None
        self.token_count = 0
        self.owner_agent = None

class Session:
    def __init__(self, session_id: str, agent_id: str):
        self.session_id = session_id
        self.agent_id = agent_id
        self.logical_blocks = []  # List of physical block IDs
        self.tokens = []          # List of tokens processed

class StitchingNeedle:
    """
    The Stitching Needle: Manages the global KV Cache memory pool (emulated on CPU using PyTorch)
    and implements zero-copy pointer stitching for matching prefix logical blocks.
    """
    def __init__(self, num_blocks: int = 256, num_layers: int = 4, num_heads: int = 4, block_size: int = 16, head_dim: int = 32):
        self.num_blocks = num_blocks
        self.num_layers = num_layers
        self.num_heads = num_heads
        self.block_size = block_size
        self.head_dim = head_dim
        
        # Pre-allocate simulated global KV Cache memory pool on CPU
        self.gpu_kv_cache = torch.zeros(
            (num_blocks, 2, num_layers, num_heads, block_size, head_dim),
            dtype=torch.float32
        )
        
        # Initialize physical blocks metadata
        self.physical_blocks = [PhysicalBlock(i) for i in range(num_blocks)]
        self.free_block_ids = list(range(num_blocks))
        
        # Map topological hash -> physical block ID
        self.hash_to_block_id = {}
        
        # Sessions registry: session_id -> Session
        self.sessions = {}

    def allocate_session(self, session_id: str, agent_id: str) -> Session:
        if session_id in self.sessions:
            raise ValueError(f"Session {session_id} already exists.")
        session = Session(session_id, agent_id)
        self.sessions[session_id] = session
        return session

    def free_session(self, session_id: str):
        if session_id not in self.sessions:
            return
        
        session = self.sessions[session_id]
        
        # Decrement ref_count for all logical blocks
        for block_id in session.logical_blocks:
            block = self.physical_blocks[block_id]
            block.ref_count -= 1
            if block.ref_count <= 0:
                block.ref_count = 0
                block.owner_agent = None
                block.token_count = 0
                if block.fingerprint in self.hash_to_block_id:
                    del self.hash_to_block_id[block.fingerprint]
                block.fingerprint = None
                if block_id not in self.free_block_ids:
                    self.free_block_ids.append(block_id)
        
        del self.sessions[session_id]

    def allocate_new_block(self, session_id: str, fingerprint: str = None) -> int:
        if not self.free_block_ids:
            raise MemoryError("Out of GPU KV Cache Memory! No free blocks available.")
        
        session = self.sessions[session_id]
        block_id = self.free_block_ids.pop(0)
        
        block = self.physical_blocks[block_id]
        block.ref_count = 1
        block.fingerprint = fingerprint
        block.owner_agent = session.agent_id
        block.token_count = 0
        
        if fingerprint:
            self.hash_to_block_id[fingerprint] = block_id
            
        session.logical_blocks.append(block_id)
        return block_id

    def stitch_block(self, session_id: str, target_block_id: int):
        session = self.sessions[session_id]
        block = self.physical_blocks[target_block_id]
        
        block.ref_count += 1
        session.logical_blocks.append(target_block_id)

    def write_kv(self, block_id: int, token_offset: int, key: torch.Tensor, value: torch.Tensor):
        self.gpu_kv_cache[block_id, 0, :, :, token_offset, :] = key
        self.gpu_kv_cache[block_id, 1, :, :, token_offset, :] = value
        self.physical_blocks[block_id].token_count = max(
            self.physical_blocks[block_id].token_count,
            token_offset + 1
        )

    def read_kv(self, block_id: int) -> Tuple[torch.Tensor, torch.Tensor]:
        return self.gpu_kv_cache[block_id, 0], self.gpu_kv_cache[block_id, 1]

    def get_status(self) -> Dict[str, Any]:
        total = self.num_blocks
        free = len(self.free_block_ids)
        allocated = total - free
        shared = sum(1 for b in self.physical_blocks if b.ref_count > 1)
        saved_blocks = sum(b.ref_count - 1 for b in self.physical_blocks if b.ref_count > 1)
        
        return {
            "total_blocks": total,
            "free_blocks": free,
            "allocated_blocks": allocated,
            "shared_blocks": shared,
            "saved_blocks": saved_blocks,
            "memory_saved_ratio": saved_blocks / total if total > 0 else 0
        }

class SimulatedEngine:
    def __init__(self, block_manager: StitchingNeedle, secure_gate: SecureGate):
        self.bm = block_manager
        self.sg = secure_gate
        self.ae = ContextHasher(block_size=block_manager.block_size)
        self.prefill_token_time = 0.003  # 3ms
        self.decode_token_time = 0.015   # 15ms

    def generate(self, session_id: str, agent_id: str, prompt: str, max_new_tokens: int = 30) -> Dict[str, Any]:
        tokens, block_hashes = self.ae.tokenize_and_hash(prompt)
        num_prompt_tokens = len(tokens)
        
        session = self.bm.allocate_session(session_id, agent_id)
        session.tokens = tokens.copy()
        
        stitched_blocks = 0
        prefilled_tokens = 0
        security_violations = 0
        
        num_prompt_blocks = len(block_hashes)
        stitching_active = True
        
        for i in range(num_prompt_blocks):
            start_tok_idx = i * self.bm.block_size
            end_tok_idx = min(start_tok_idx + self.bm.block_size, num_prompt_tokens)
            block_len = end_tok_idx - start_tok_idx
            
            fingerprint = block_hashes[i]
            cached_block_id = self.bm.hash_to_block_id.get(fingerprint)
            
            if cached_block_id is not None and stitching_active:
                owner = self.bm.physical_blocks[cached_block_id].owner_agent
                
                if self.sg.authorize_stitch(owner, agent_id, cached_block_id):
                    self.bm.stitch_block(session_id, cached_block_id)
                    stitched_blocks += 1
                else:
                    security_violations += 1
                    stitching_active = False
                    
                    new_block_id = self.bm.allocate_new_block(session_id, fingerprint=None)
                    self._simulate_prefill(new_block_id, block_len)
                    prefilled_tokens += block_len
            else:
                stitching_active = False
                reg_hash = fingerprint if block_len == self.bm.block_size else None
                new_block_id = self.bm.allocate_new_block(session_id, fingerprint=reg_hash)
                self._simulate_prefill(new_block_id, block_len)
                prefilled_tokens += block_len
                
        prefill_time = prefilled_tokens * self.prefill_token_time
        time.sleep(prefill_time)
        
        # Generation response text
        mock_responses = [
            "Processed context securely. Verification completed. Audit matches financial guidelines.",
            "Analyzing shared indices. Compliance check passed without anomalies.",
            "Stitched memory access validated. No policy breaches detected. Report generated.",
            "Cross-agent context retrieval verified. Zero prefill overhead achieved."
        ]
        response_text = random.choice(mock_responses)
        response_tokens = self.ae.tokenizer.tokenize(response_text)[:max_new_tokens]
        
        last_block_id = session.logical_blocks[-1] if session.logical_blocks else None
        
        for g_tok in response_tokens:
            time.sleep(self.decode_token_time)
            session.tokens.append(g_tok)
            
            total_toks = len(session.tokens)
            offset = (total_toks - 1) % self.bm.block_size
            
            if offset == 0 or not session.logical_blocks:
                last_block_id = self.bm.allocate_new_block(session_id, fingerprint=None)
            
            self._write_mock_token_kv(last_block_id, offset)
            
        decode_time = len(response_tokens) * self.decode_token_time
        total_time = prefill_time + decode_time
        
        skipped_tokens = num_prompt_tokens - prefilled_tokens
        prefill_time_saved = skipped_tokens * self.prefill_token_time
        
        return {
            "session_id": session_id,
            "agent_id": agent_id,
            "prompt_tokens": num_prompt_tokens,
            "generated_tokens": len(response_tokens),
            "generated_text": "".join(response_tokens),
            "prefilled_tokens": prefilled_tokens,
            "skipped_tokens": skipped_tokens,
            "stitched_blocks": stitched_blocks,
            "security_violations": security_violations,
            "prefill_time_ms": int(prefill_time * 1000),
            "prefill_time_saved_ms": int(prefill_time_saved * 1000),
            "decode_time_ms": int(decode_time * 1000),
            "total_time_ms": int(total_time * 1000),
            "logical_blocks": session.logical_blocks.copy()
        }

    def _simulate_prefill(self, block_id: int, block_len: int):
        for offset in range(block_len):
            self._write_mock_token_kv(block_id, offset)

    def _write_mock_token_kv(self, block_id: int, offset: int):
        key = torch.randn((self.bm.num_layers, self.bm.num_heads, self.bm.head_dim))
        value = torch.randn((self.bm.num_layers, self.bm.num_heads, self.bm.head_dim))
        self.bm.write_kv(block_id, offset, key, value)

class StitcherMesh:
    """
    StitcherMesh: High-level configuration plane representing the LLM inference mesh backend.
    In the real library, this acts as the control gateway to vLLM's local or distributed engine.
    In the MVP, this serves the simulated block manager and PyTorch cache memory pool.
    """
    def __init__(self, backend: str = "vllm", model: str = "meta-llama/Llama-3.1-8B-Instruct"):
        self.backend = backend
        self.model = model
        
        # Instantiate core modules
        self.bm = StitchingNeedle(num_blocks=256, num_layers=4, num_heads=4, block_size=16, head_dim=32)
        self.sg = SecureGate()
        self.engine = SimulatedEngine(self.bm, self.sg)
        
        # State tracking
        self._current_agent_id = None

    def generate(self, prompt: str, agent_id: Optional[str] = None, fingerprint: Optional[str] = None, max_tokens: int = 30) -> Dict[str, Any]:
        """
        Executes a completion generation request.
        Allows passing standard parameters as requested in the Quick Start example.
        """
        # Resolve request parameters
        resolved_agent = agent_id or self._current_agent_id or "AgentA"
        # Always generate a unique request session ID to prevent collisions.
        # Prefix caching is content-addressed and handled automatically by the hasher.
        session_id = f"sess_{resolved_agent}_{random.randint(100000, 999999)}"
        
        # Return output
        return self.engine.generate(session_id, resolved_agent, prompt, max_tokens)

def stitch_agent(mesh: StitcherMesh):
    """
    Decorator for multi-agent workflows.
    Binds the agent's function name to the execution context of the StitcherMesh.
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            mesh._current_agent_id = func.__name__
            try:
                return func(*args, **kwargs)
            finally:
                mesh._current_agent_id = None
        return wrapper
    return decorator
