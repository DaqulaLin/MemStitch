class SecureGate:
    """
    The Secure Gate: Zero-trust data fence.
    Ensures that an agent requesting block sharing has explicit permission
    to read the context slices created by the owning agent.
    """
    def __init__(self):
        # Default policies map: owner_agent -> set of allowed requester_agents
        # By default, agents can always read their own caches.
        self.policies = {
            "AgentA": {"AgentA", "AgentB"},  # AgentA (e.g. Legal) allows AgentB (e.g. Finance) to read
            "AgentB": {"AgentB"},            # AgentB (e.g. Finance) is private
            "AgentC": {"AgentC"},            # AgentC (e.g. Auditor) is private
        }

    def add_policy(self, owner_agent: str, allowed_reader: str):
        if owner_agent not in self.policies:
            self.policies[owner_agent] = {owner_agent}
        self.policies[owner_agent].add(allowed_reader)

    def remove_policy(self, owner_agent: str, allowed_reader: str):
        if owner_agent in self.policies and allowed_reader != owner_agent:
            self.policies[owner_agent].discard(allowed_reader)

    def authorize_stitch(self, owner_agent: str, requester_agent: str, block_id: int = None) -> bool:
        """
        Validates if the requester_agent is allowed to stitch a block owned by owner_agent.
        Treats missing owner_agent as unauthorized to avoid accidental allow.
        """
        # Missing or empty owner should be treated as DENY to avoid accidental authorization.
        if not owner_agent:
            return False
            
        if owner_agent == requester_agent:
            return True
            
        allowed_readers = self.policies.get(owner_agent, {owner_agent})
        return requester_agent in allowed_readers

    def get_policies(self) -> dict:
        return {owner: list(readers) for owner, readers in self.policies.items()}
