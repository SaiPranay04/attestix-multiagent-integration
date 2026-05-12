# Regulated AI Orchestration Using Attestix

An internship project demonstrating the integration of the **Attestix Protocol** as a Zero-Trust security middleware across four multi-agent AI systems built with different orchestration frameworks.

Each domain runs two pipelines side by side:
- `agents/` — unregulated baseline (no security layer)
- `c_agents/` — regulated pipeline (Attestix-secured)

---

## Domains

| Domain | Main Script | Frameworks Used |
|--------|-------------|-----------------|
| **Hospital** — Autonomous Medical Board | `Hospital/c_agents/compliant_medical_board.py` | LangChain · CrewAI · Semantic Kernel · OpenAI SDK |
| **Finance** — Algorithmic Hedge Fund | `Agents/compliant_main_finance.py` | LangChain · CrewAI · Semantic Kernel · OpenAI SDK |
| **ESG** — Global Supply Chain Auditor | `ESG/compliant_main_esg.py` | LangChain · CrewAI · OpenAI SDK |
| **Court** — Autonomous Legal Advisory Panel | `Court/compliant_main_court.py` | LangGraph · CrewAI · Semantic Kernel · OpenAI SDK |

---

## Prerequisites

- Python 3.11+
- A [Groq API key](https://console.groq.com) (free tier is enough)
- *(Optional)* An EVM wallet private key for Base Sepolia blockchain anchoring

---

## Setup

### 1. Clone the repo

```bash
git clone https://github.com/<your-username>/regulated-ai-orchestration.git
cd regulated-ai-orchestration
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

This installs all five frameworks (LangChain, LangGraph, CrewAI, Semantic Kernel, OpenAI SDK) and Attestix in one command.

### 4. Configure environment variables

Each domain folder has its own `.env` file. Copy the template and fill in your keys:

```bash
# Hospital
cp Hospital/.env.example Hospital/.env

# Finance
cp Agents/.env.example Agents/.env
```

Minimum required in each `.env`:

```env
GROQ_API_KEY=your_groq_api_key_here
```

Optional (only needed for blockchain anchoring):

```env
EVM_PRIVATE_KEY=0xyour_private_key_here
BASE_RPC_URL=https://base-sepolia-rpc.publicnode.com
```

> **Warning:** Never commit `.env` files. They are already in `.gitignore`.

To generate a fresh EVM wallet (testnet only):

```bash
python -c "from eth_account import Account; a = Account.create(); print('Address:', a.address); print('Key:', a.key.hex())"
```

Fund it with free testnet ETH at: https://www.coinbase.com/faucets/base-ethereum-sepolia-faucet

---

## Running a Domain

### Regulated run (with Attestix)

```bash
# Hospital
python Hospital/c_agents/compliant_medical_board.py

# Finance
python Agents/compliant_main_finance.py

# ESG
python ESG/compliant_main_esg.py

# Court
python Court/compliant_main_court.py
```

### Unregulated baseline (without Attestix)

```bash
python Hospital/agents/medical_board.py
python Agents/main_finance.py
python ESG/main_esg.py
python Court/main_court.py
```

---

## What Attestix Adds

All four regulated pipelines use a single shared client from `shared/attestix_client.py`. Each domain configures it with a 9-line shim.

| Security Pillar | Attestix Service | What it does |
|---|---|---|
| Agent Identity | `IdentityService` | Ed25519 DID + Universal Agent Identity Token per agent |
| Access Control | `DelegationService` | UCAN JWT token gates each inter-agent handoff |
| Role Certification | `CredentialService` | W3C Verifiable Credential signed per agent role |
| Audit Logging | `ProvenanceService` | SHA-256 Merkle hash-chained tamper-evident log |
| Compliance | `ComplianceService` | EU AI Act Annex III profile, blocks unregistered agents |
| Blockchain Anchor | `BlockchainService` | Merkle root anchored to Base Sepolia via EAS (optional) |

Local data is stored in `~/.attestix/` — no external database required.

---

## Project Structure

```
regulated-ai-orchestration/
├── shared/
│   └── attestix_client.py       # Shared parameterised AttestixManager
├── Hospital/
│   ├── agents/                  # Unregulated pipeline
│   ├── c_agents/                # Regulated pipeline
│   └── .env                     # GROQ_API_KEY, EVM_PRIVATE_KEY
├── Agents/                      # Finance domain
├── ESG/                         # ESG domain
├── Court/                       # Court domain
├── SSD_Research_Project(2)/     # LaTeX project report
├── requirements.txt
└── .gitignore
```

---

## Report

The full project report (LaTeX source) is in `SSD_Research_Project(2)/`. Upload `attestix_report_overleaf.zip` directly to [Overleaf](https://overleaf.com) to compile.

---

## References

- Attestix Protocol: https://attestix.io/docs
- Attestix PyPI: https://pypi.org/project/attestix/
- Base Sepolia EAS Explorer: https://base-sepolia.easscan.org
- EU AI Act: https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689
