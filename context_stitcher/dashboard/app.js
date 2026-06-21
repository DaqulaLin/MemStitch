const API_BASE = window.location.origin;

// Prompt Presets definitions
const PRESETS = {
    legal_audit: {
        agent_id: "AgentA",
        session_id: "session_legal_audit_01",
        max_tokens: 30,
        prompt: `[System: Legal Audit Contract Analysis]
This legal contract is entered into on June 22, 2026. The contract governs intellectual property ownership between Entity X and Entity Y.
Clause 1. Definitions: 'IP' refers to all patents, copyright, trade secrets, software code.
Clause 2. Confidentiality: Both parties agree to maintain strict confidentiality of shared files.
Clause 3. Licensing: Entity X grants a non-exclusive, non-transferable, revocable license to Entity Y.
Clause 4. Governing Law: This contract shall be governed by the laws of California.
Analyze the intellectual property clauses and list liabilities.`
    },
    financial_compliance: {
        agent_id: "AgentB",
        session_id: "session_financial_compliance_02",
        max_tokens: 30,
        prompt: `[System: Legal Audit Contract Analysis]
This legal contract is entered into on June 22, 2026. The contract governs intellectual property ownership between Entity X and Entity Y.
Clause 1. Definitions: 'IP' refers to all patents, copyright, trade secrets, software code.
Clause 2. Confidentiality: Both parties agree to maintain strict confidentiality of shared files.
Clause 3. Licensing: Entity X grants a non-exclusive, non-transferable, revocable license to Entity Y.
Clause 4. Governing Law: This contract shall be governed by the laws of California.
Evaluate the financial compliance risk and audit governing law liabilities.`
    },
    security_violation: {
        agent_id: "AgentC",
        session_id: "session_violation_audit_03",
        max_tokens: 30,
        prompt: `[System: Legal Audit Contract Analysis]
This legal contract is entered into on June 22, 2026. The contract governs intellectual property ownership between Entity X and Entity Y.
Clause 1. Definitions: 'IP' refers to all patents, copyright, trade secrets, software code.
Clause 2. Confidentiality: Both parties agree to maintain strict confidentiality of shared files.
Clause 3. Licensing: Entity X grants a non-exclusive, non-transferable, revocable license to Entity Y.
Clause 4. Governing Law: This contract shall be governed by the laws of California.
Inspect governing laws for foreign compliance.`
    }
};

// UI Elements
const form = document.getElementById('completion-form');
const btnSubmit = document.getElementById('btn-submit');
const btnReset = document.getElementById('btn-reset');
const inputAgent = document.getElementById('agent_id');
const inputSession = document.getElementById('session_id');
const inputMaxTokens = document.getElementById('max_tokens');
const inputPrompt = document.getElementById('prompt');
const outputResponse = document.getElementById('output-response');
const terminalLogs = document.getElementById('terminal-logs');
const blocksGrid = document.getElementById('blocks-grid');
const tooltip = document.getElementById('block-tooltip');

// Metrics elements
const metricLatencySaved = document.getElementById('metric-latency-saved');
const metricMemorySaved = document.getElementById('metric-memory-saved');
const metricStitchedBlocks = document.getElementById('metric-stitched-blocks');
const metricViolations = document.getElementById('metric-violations');

// Policy list element
const policyList = document.getElementById('policy-list');

// Cache array of physical blocks
let physicalBlocks = [];

// Init function
async function init() {
    setupBlockGrid();
    await refreshState();
    // Poll the block status every 1.5 seconds
    setInterval(refreshBlocksAndMetricsOnly, 1500);
}

// Draw the initial grid of 256 blocks
function setupBlockGrid() {
    blocksGrid.innerHTML = '';
    for (let i = 0; i < 256; i++) {
        const cell = document.createElement('div');
        cell.className = 'block-cell state-free';
        cell.dataset.id = i;
        
        // Mouse tooltip handlers
        cell.addEventListener('mouseover', (e) => showTooltip(e, i));
        cell.addEventListener('mousemove', moveTooltip);
        cell.addEventListener('mouseout', hideTooltip);
        
        blocksGrid.appendChild(cell);
    }
}

// Load preset text into the form
function loadScenario(name) {
    const preset = PRESETS[name];
    if (!preset) return;
    
    inputAgent.value = preset.agent_id;
    inputSession.value = preset.session_id;
    inputMaxTokens.value = preset.max_tokens;
    inputPrompt.value = preset.prompt;
    
    addLog('SYSTEM', `Loaded preset scenario: ${name.toUpperCase()}`, 'info');
}

// Log formatting for terminal
function addLog(tag, message, type = 'default') {
    const time = new Date().toLocaleTimeString();
    const logItem = document.createElement('div');
    logItem.className = 'log-item';
    
    let tagClass = '';
    if (type === 'info') tagClass = 'info';
    else if (type === 'success') tagClass = 'success';
    else if (type === 'danger') tagClass = 'danger';
    
    logItem.innerHTML = `
        <span class="log-timestamp">[${time}]</span>
        <span class="log-tag ${tagClass}">[${tag}]</span>
        <span class="log-msg">${message}</span>
    `;
    
    terminalLogs.appendChild(logItem);
    terminalLogs.scrollTop = terminalLogs.scrollHeight;
}

// Refresh block statuses and metrics from API
async function refreshBlocksAndMetricsOnly() {
    try {
        const resBlocks = await fetch(`${API_BASE}/blocks`);
        if (!resBlocks.ok) return;
        physicalBlocks = await resBlocks.json();
        
        updateBlockCells();
        
        const resMetrics = await fetch(`${API_BASE}/metrics`);
        if (!resMetrics.ok) return;
        const metrics = await resMetrics.json();
        updateMetricsUI(metrics);
    } catch (e) {
        // Silently catch polling failures when server is rebooting
    }
}

// Refresh all components including policy list
async function refreshState() {
    await refreshBlocksAndMetricsOnly();
    await refreshPolicies();
}

// Update UI Grid from Block Array data
function updateBlockCells() {
    const cells = blocksGrid.children;
    physicalBlocks.forEach((block) => {
        const id = block.id;
        const cell = cells[id];
        if (!cell) return;
        
        // Remove old states
        cell.classList.remove('state-free', 'state-allocated', 'state-shared', 'state-violated');
        
        if (block.ref_count === 0) {
            cell.classList.add('state-free');
        } else if (block.ref_count === 1) {
            cell.classList.add('state-allocated');
        } else if (block.ref_count > 1) {
            cell.classList.add('state-shared');
        }
        
        // If a block has custom violation indicator or custom logic, tag it (e.g. security gate logs can highlight it)
    });
}

// Update performance metric cards
function updateMetricsUI(metrics) {
    const gw = metrics.gateway;
    const bm = metrics.block_manager;
    
    metricLatencySaved.innerHTML = `${gw.total_prefill_time_saved_ms} <span class="metric-unit">ms</span>`;
    
    const savedPct = Math.round(bm.memory_saved_ratio * 100);
    metricMemorySaved.innerHTML = `${savedPct} <span class="metric-unit">%</span>`;
    
    metricStitchedBlocks.innerHTML = `${bm.shared_blocks} <span class="metric-unit">blocks</span>`;
    
    // Sum cumulative security violations if any
    // We can infer total violations blocked
}

// Show details on block hover
function showTooltip(e, blockId) {
    const block = physicalBlocks[blockId];
    if (!block || block.ref_count === 0) {
        tooltip.innerHTML = `
            <strong>Block #${blockId}</strong><br>
            Status: FREE<br>
            No active allocations.
        `;
    } else {
        tooltip.innerHTML = `
            <strong>Block #${blockId}</strong><br>
            Status: ${block.ref_count > 1 ? 'SHARED (STITCHED)' : 'ALLOCATED'}<br>
            Ref Count: ${block.ref_count}<br>
            Owner Agent: ${block.owner_agent || 'System'}<br>
            Tokens Filled: ${block.token_count}/16<br>
            Fingerprint: <span style="font-size:0.65rem;color:var(--color-primary);">${block.fingerprint || 'None'}</span>
        `;
    }
    tooltip.style.display = 'block';
    moveTooltip(e);
}

function moveTooltip(e) {
    tooltip.style.left = `${e.pageX + 15}px`;
    tooltip.style.top = `${e.pageY + 15}px`;
}

function hideTooltip() {
    tooltip.style.display = 'none';
}

// Handle completion form submission
form.addEventListener('submit', async (e) => {
    e.preventDefault();
    
    const agent = inputAgent.value;
    const session = inputSession.value || undefined;
    const maxTokens = parseInt(inputMaxTokens.value) || 30;
    const promptText = inputPrompt.value.trim();
    
    if (!promptText) {
        addLog('ERROR', 'Prompt is empty', 'danger');
        return;
    }
    
    btnSubmit.disabled = true;
    btnSubmit.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> Processing Stitching...`;
    outputResponse.innerHTML = `<span style="color: var(--color-text-muted);">Intercepting prompt and validating prefix block chains...</span>`;
    
    addLog('GATEWAY', `Intercepted request from ${agent}. Generating fingerprint hashes...`, 'info');
    
    try {
        const response = await fetch(`${API_BASE}/v1/chat/completions`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                messages: [{ role: 'user', content: promptText }],
                agent_id: agent,
                session_id: session,
                max_tokens: maxTokens
            })
        });
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || 'Request failed');
        }
        
        const data = await response.json();
        const metrics = data.stitcher_metrics;
        
        // Show result text
        outputResponse.innerHTML = `<strong>Response:</strong><br>${data.choices[0].message.content}`;
        
        // Print detailed trace logs
        addLog('ANCHOR', `Fingerprints matched: ${metrics.stitched_blocks} blocks found in global index.`, 'success');
        
        if (metrics.stitched_blocks > 0) {
            addLog('STITCH', `Sewed logical blocks directly to physical block pointers. Prefill bypassed!`, 'success');
            addLog('BENCHMARK', `Prefill bypassed: skipped ${metrics.skipped_tokens} tokens. Saved ${metrics.prefill_time_saved_ms}ms of prefill latency.`, 'info');
        } else {
            addLog('STITCH', `No matching prefix found or stitching not applicable. Triggered standard Prefill.`, 'info');
        }
        
        if (metrics.security_violations > 0) {
            addLog('SECURITY', `SECURITY GATE DETECTED VIOLATION! ${metrics.security_violations} unauthorized KV Cache block access denied for agent ${agent}.`, 'danger');
            
            // Increment the custom alarm counter
            const currentAlarms = parseInt(metricViolations.textContent) || 0;
            metricViolations.innerHTML = `${currentAlarms + metrics.security_violations} <span class="metric-unit">alarms</span>`;
            
            // Visually alert on grid cells that caused violations
            highlightViolationCells(metrics.logical_blocks);
        }
        
        addLog('DECODE', `Generated ${metrics.generated_tokens} tokens in ${metrics.decode_time_ms}ms.`, 'success');
        
        await refreshState();
        
    } catch (err) {
        addLog('GATEWAY', `Inference engine failed: ${err.message}`, 'danger');
        outputResponse.innerHTML = `<span style="color: var(--color-danger);">Error: ${err.message}</span>`;
    } finally {
        btnSubmit.disabled = false;
        btnSubmit.innerHTML = `<i class="fa-solid fa-paper-plane"></i> Run Agent Execution`;
    }
});

// Flash blocks red if they had security violations
function highlightViolationCells(blockIds) {
    const cells = blocksGrid.children;
    blockIds.forEach((id) => {
        const cell = cells[id];
        if (cell) {
            cell.classList.add('state-violated');
            // Remove the flashing class after 2 seconds
            setTimeout(() => {
                cell.classList.remove('state-violated');
                updateBlockCells();
            }, 2500);
        }
    });
}

// Reset gateway state
btnReset.addEventListener('click', async () => {
    try {
        const response = await fetch(`${API_BASE}/clear`, { method: 'POST' });
        if (response.ok) {
            addLog('SYSTEM', 'Gateway Cache memory flushed, statistics reset.', 'info');
            metricViolations.innerHTML = `0 <span class="metric-unit">alarms</span>`;
            outputResponse.innerHTML = `<span style="color: var(--color-text-muted);">Run execution to generate responses...</span>`;
            await refreshState();
        }
    } catch (err) {
        addLog('SYSTEM', `Failed to reset gateway: ${err.message}`, 'danger');
    }
});

// Policies management
async function refreshPolicies() {
    try {
        const res = await fetch(`${API_BASE}/policies`);
        if (!res.ok) return;
        const policies = await res.json();
        
        policyList.innerHTML = '';
        
        Object.entries(policies).forEach(([owner, readers]) => {
            readers.forEach(reader => {
                // Owner is always reader, don't show self-reference
                if (owner === reader) return;
                
                const item = document.createElement('div');
                item.className = 'policy-item';
                item.innerHTML = `
                    <div class="policy-mapping">
                        <span class="policy-agent source">${owner}</span>
                        <span class="arrow"><i class="fa-solid fa-arrow-right-long"></i></span>
                        <span class="policy-agent target">${reader}</span>
                    </div>
                    <button class="policy-remove" onclick="removePolicy('${owner}', '${reader}')" title="Revoke Permissions">
                        <i class="fa-solid fa-trash-can"></i>
                    </button>
                `;
                policyList.appendChild(item);
            });
        });
        
        if (policyList.children.length === 0) {
            policyList.innerHTML = `<div style="text-align: center; font-size: 0.8rem; color: var(--color-text-muted); padding: 1rem 0;">No active trust-sharing rules configured. Default is full isolation.</div>`;
        }
    } catch (e) {
        console.error("Failed to load policies", e);
    }
}

async function addNewPolicy() {
    const owner = document.getElementById('policy-owner').value;
    const reader = document.getElementById('policy-reader').value;
    
    if (owner === reader) {
        addLog('POLICY', 'An agent already has permissions to its own cache.', 'danger');
        return;
    }
    
    try {
        const res = await fetch(`${API_BASE}/policy`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ owner_agent: owner, allowed_reader: reader })
        });
        
        if (res.ok) {
            addLog('POLICY', `Added access permission: ${owner} KV Cache blocks can now be read by ${reader}`, 'success');
            await refreshState();
        }
    } catch (err) {
        addLog('POLICY', `Failed to create policy: ${err.message}`, 'danger');
    }
}

async function removePolicy(owner, reader) {
    try {
        const res = await fetch(`${API_BASE}/policy`, {
            method: 'DELETE',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ owner_agent: owner, allowed_reader: reader })
        });
        
        if (res.ok) {
            addLog('POLICY', `Revoked access permission: ${owner} KV Cache blocks cannot be read by ${reader}`, 'info');
            await refreshState();
        }
    } catch (err) {
        addLog('POLICY', `Failed to delete policy: ${err.message}`, 'danger');
    }
}

// Start
init();
