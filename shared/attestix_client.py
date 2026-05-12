"""
Shared Attestix Manager — single source of truth for all 4 domains.

Each project's c_agents/attestix_client.py calls make_attestix_client()
with its own domain config and gets back a fully configured singleton.
"""

from attestix.services.identity_service import IdentityService
from attestix.services.compliance_service import ComplianceService
from attestix.services.credential_service import CredentialService
from attestix.services.delegation_service import DelegationService
from attestix.services.provenance_service import ProvenanceService
from attestix.services.blockchain_service import BlockchainService


class AttestixManager:
    """
    Domain-agnostic wrapper around the Attestix protocol services.
    Instantiated once per project via make_attestix_client().
    """

    def __init__(self, issuer_name: str, capabilities: list, credential_type: str, risk_label: str, domain_label: str):
        self.issuer_name = issuer_name
        self.capabilities = capabilities
        self.credential_type = credential_type
        self.risk_label = risk_label
        self.domain_label = domain_label

        self.identity_svc = IdentityService()
        self.compliance_svc = ComplianceService()
        self.credential_svc = CredentialService()
        self.delegation_svc = DelegationService()
        self.provenance_svc = ProvenanceService()
        self.blockchain_svc = BlockchainService()

        self.agent_cache = {}
        self._agent_names = {}       # agent_id -> display_name (for audit trail labels)
        self._session_receipts = []  # ordered list of provenance receipts this session

    # -------------------------------------------------------------------------
    # Identity
    # -------------------------------------------------------------------------

    def provision_identity(self, agent_name: str, framework: str) -> str:
        """Creates an Ed25519-backed DID for an agent."""
        print(f" [Attestix Identity] Provisioning Official Identity for {agent_name}...")

        agent = self.identity_svc.create_identity(
            display_name=agent_name,
            source_protocol=framework.lower(),
            capabilities=self.capabilities,
            description=f"{framework} agent operating in {self.domain_label}",
            issuer_name=self.issuer_name
        )

        agent_id = agent["agent_id"]
        self.agent_cache[agent_name] = agent_id
        self._agent_names[agent_id] = agent_name

        did = agent["issuer"]["did"]
        print(f"   -> DID:  {did}")
        print(f"   -> UAIT: {agent_id}")
        return agent_id

    # -------------------------------------------------------------------------
    # Compliance
    # -------------------------------------------------------------------------

    def setup_compliance(self, agent_id: str, purpose: str):
        """Generates an EU AI Act risk profile for an agent."""
        print(f" [Attestix Compliance] Generating EU AI Act Profile for {agent_id}...")
        self.compliance_svc.create_compliance_profile(
            agent_id=agent_id,
            risk_category="high",
            provider_name=self.issuer_name,
            intended_purpose=purpose
        )
        print(f"   -> Profile created. Risk: High ({self.risk_label})")

    def check_conformity(self, agent_id: str) -> bool:
        """
        Gatekeeper check — reads the local compliance store and blocks
        execution if no compliance profile has been registered for this agent.
        No network call needed; Attestix stores everything in ~/.attestix/.
        """
        name = self._agent_names.get(agent_id, agent_id[:8])
        print(f" [Attestix Compliance] Conformity Gatekeeper: {name}...")
        profile = self.compliance_svc.get_compliance_profile(agent_id)
        if not profile:
            print(f"   -> BLOCKED. '{name}' has no compliance profile. Call setup_compliance() first.")
            return False
        print(f"   -> PASS. Risk: {profile.get('risk_category', 'unknown').upper()} | Profile: {profile.get('profile_id', '')[:8]}")
        return True

    # -------------------------------------------------------------------------
    # Credentials
    # -------------------------------------------------------------------------

    def issue_credential(self, agent_id: str, role: str):
        """Mints a W3C Verifiable Credential for an agent."""
        print(f" [Attestix Credentials] Minting W3C Verifiable Credential for role '{role}'...")
        vc = self.credential_svc.issue_credential(
            subject_id=agent_id,
            credential_type=self.credential_type,
            issuer_name=self.issuer_name,
            claims={"role": role, "certified": True}
        )
        print(f"   -> Issued VC signed with {vc['proof']['type']}")

    # -------------------------------------------------------------------------
    # Delegation
    # -------------------------------------------------------------------------

    def delegate_capability(self, issuer_id: str, audience_id: str, capability: str) -> str:
        """Issues a UCAN delegation token from one agent to another."""
        issuer_name = self._agent_names.get(issuer_id, issuer_id[:8])
        audience_name = self._agent_names.get(audience_id, audience_id[:8])
        print(f" [Attestix Delegation] '{issuer_name}' delegating '{capability}' to '{audience_name}'...")
        token = self.delegation_svc.create_delegation(
            issuer_agent_id=issuer_id,
            audience_agent_id=audience_id,
            capabilities=[capability]
        )
        print(f"   -> UCAN Delegation Token created.")
        return token.get("token", "UNKNOWN_TOKEN")

    def verify_token(self, token: str, required_capability: str) -> None:
        """
        UCAN Delegation Gate — verifies a token has the required capability.
        Raises PermissionError and blocks execution if the token is invalid,
        expired, revoked, or does not include the required capability.
        """
        print(f" [Attestix Gate] Verifying UCAN token for capability '{required_capability}'...")
        result = self.delegation_svc.verify_delegation(token)

        if not result.get("valid"):
            raise PermissionError(
                f"[Attestix] Access DENIED — {result.get('reason', 'invalid token')}"
            )

        caps = result.get("capabilities", [])
        if required_capability not in caps:
            raise PermissionError(
                f"[Attestix] Access DENIED — token lacks '{required_capability}'. "
                f"Granted capabilities: {caps}"
            )

        delegator = self._agent_names.get(result.get("delegator", ""), result.get("delegator", "unknown")[:8])
        print(f"   -> VERIFIED  | Delegator: {delegator} | Capability: '{required_capability}' granted")

    # -------------------------------------------------------------------------
    # Provenance
    # -------------------------------------------------------------------------

    def log_action(self, agent_id: str, action_type: str, input_data: str, output_data: str, delegation_token: str = None):
        """Hash-chains an agent action into the Merkle provenance log."""
        name = self._agent_names.get(agent_id, agent_id[:8])
        print(f" [Attestix Provenance] Hash-chaining '{action_type}' for {name}...")

        official_type = "data_access" if "DB" in action_type else "inference"

        receipt = self.provenance_svc.log_action(
            agent_id=agent_id,
            action_type=official_type,
            input_summary=str(input_data)[:200],
            output_summary=str(output_data)[:200],
            decision_rationale=f"UCAN Token: {delegation_token[:16]}..." if delegation_token else "Self-directed"
        )

        if "error" in receipt:
            print(f"   -> [ERROR] {receipt['error']}")
        else:
            self._session_receipts.append({
                "agent_id": agent_id,
                "agent_name": name,
                "action_type": action_type,
                "log_id": receipt["log_id"],
                "timestamp": receipt["timestamp"],
                "prev_hash": receipt["prev_hash"],
                "chain_hash": receipt["chain_hash"],
            })
            print(f"   -> Receipt {receipt['log_id'][:8]} added to Merkle Log.")
            print(f"   -> Prev Hash:    {receipt['prev_hash'][:16]}...")
            print(f"   -> Current Hash: {receipt['chain_hash'][:16]}...")

    # -------------------------------------------------------------------------
    # Audit Trail
    # -------------------------------------------------------------------------

    def print_audit_trail(self):
        """
        Prints the full cryptographic Merkle chain from this session.
        Call this at the end of a run to surface the provenance to reviewers.
        """
        print("\n" + "=" * 62)
        print("  CRYPTOGRAPHIC AUDIT TRAIL  —  Merkle Provenance Chain")
        print("=" * 62)

        if not self._session_receipts:
            print("  No entries recorded this session.")
            print("=" * 62)
            return

        for i, r in enumerate(self._session_receipts):
            connector = "  GENESIS" if r["prev_hash"] == "0" * 64 else f"  Entry #{i + 1}"
            print(f"\n{connector}  |  {r['agent_name']}  ({r['action_type']})")
            print(f"  Log ID:       {r['log_id']}")
            print(f"  Timestamp:    {r['timestamp']}")
            print(f"  Prev Hash:    {r['prev_hash'][:32]}...")
            print(f"  Chain Hash:   {r['chain_hash'][:32]}...")
            if i < len(self._session_receipts) - 1:
                print(f"       ↓")

        print(f"\n  {len(self._session_receipts)} entries. Chain is tamper-evident.")
        print(f"  Full log: ~/.attestix/provenance.json")
        print("=" * 62 + "\n")


    def anchor_to_blockchain(self, agent_id: str):
        """
        Computes the RFC 6962 Merkle root of the agent's audit entries and
        anchors it to Base Sepolia via EAS. Requires EVM_PRIVATE_KEY in .env.
        Falls back gracefully with setup instructions if not configured.
        """
        name = self._agent_names.get(agent_id, agent_id[:8])
        print(f"\n [Attestix Blockchain] Anchoring '{name}' audit batch to Base Sepolia...")

        if not self.blockchain_svc.is_configured:
            print(f"   -> Blockchain not configured. To enable:")
            print(f"      1. Generate wallet: python -c \"from eth_account import Account; a = Account.create(); print(a.key.hex())\"")
            print(f"      2. Fund it: https://www.coinbase.com/faucets/base-ethereum-sepolia-faucet")
            print(f"      3. Add to .env:  EVM_PRIVATE_KEY=<your_key>")
            return

        result = self.blockchain_svc.anchor_audit_batch(agent_id=agent_id)

        if "error" in result:
            print(f"   -> [ERROR] {result['error']}")
        else:
            meta = result.get("batch_metadata", {})
            print(f"   -> Merkle Root:  {meta.get('merkle_root', '')[:32]}...")
            print(f"   -> Entries:      {meta.get('entry_count')} audit log entries")
            print(f"   -> TX Hash:      {result.get('tx_hash', '')}")
            print(f"   -> Explorer:     {result.get('explorer_url', '')}")
            print(f"   -> Attestation:  {result.get('attestation_uid', '')}")
            print(f"   -> IMMUTABLE. This audit cannot be disputed or deleted.")


def make_attestix_client(
    issuer_name: str,
    capabilities: list,
    credential_type: str,
    risk_label: str,
    domain_label: str,
) -> AttestixManager:
    """Factory function — call this in each project's attestix_client.py."""
    return AttestixManager(
        issuer_name=issuer_name,
        capabilities=capabilities,
        credential_type=credential_type,
        risk_label=risk_label,
        domain_label=domain_label,
    )
