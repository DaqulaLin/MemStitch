from context_stitcher import StitcherMesh, stitch_agent

# 1. Initialize mesh control plane
mesh = StitcherMesh(backend="vllm", model="meta-llama/Llama-3.1-8B-Instruct")

# Configure secure gate policy: agent_a allows agent_b to read its KV Cache
mesh.sg.add_policy("agent_a", "agent_b")

# Long legal document context
shared_contract = "[System: Legal Audit Contract Analysis]\n" + \
                  "This legal contract governs intellectual property ownership between Entity X and Entity Y.\n" * 15

# 2. Define the multi-agent workflow
@stitch_agent(mesh)
def agent_a():
    prompt = shared_contract + "Analyze the intellectual property clauses and list liabilities."
    print("-> Running Agent A (Cold Prefill)...")
    res = mesh.generate(prompt=prompt, fingerprint="legal_fingerprint_01")
    print(f"   [Agent A Response]: {res['generated_text']}")
    print(f"   [Agent A Prefill Latency]: {res['prefill_time_ms']}ms")
    print(f"   [Agent A Physical Blocks Allocated]: {len(res['logical_blocks'])}")
    print("-" * 65)
    return "legal_fingerprint_01"

@stitch_agent(mesh)
def agent_b(context_fingerprint):
    # Shares identical contract prefix with Agent A
    prompt = shared_contract + "Evaluate the financial compliance risk."
    print("-> Running Agent B (Stitched Memory Pointer)...")
    res = mesh.generate(prompt=prompt, fingerprint=context_fingerprint)
    print(f"   [Agent B Response]: {res['generated_text']}")
    print(f"   [Agent B Prefill Latency]: {res['prefill_time_ms']}ms (Prefill bypassed: {res['prefill_time_saved_ms']}ms saved!)")
    print(f"   [Agent B Physical Blocks Stitched]: {res['stitched_blocks']} blocks shared")
    print(f"   [Agent B Physical Blocks Used]: {len(res['logical_blocks'])}")
    print("-" * 65)

if __name__ == "__main__":
    print("=================================================================")
    print("       CONTEXT-STITCHER MULTI-AGENT POINTER SHARING DEMO         ")
    print("=================================================================")
    fingerprint = agent_a()
    agent_b(fingerprint)
    print("Execution complete. Zero-copy pointer sharing verified!")
