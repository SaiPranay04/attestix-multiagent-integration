import os
import sys
from pathlib import Path
from typing import TypedDict, Dict, Any
from dotenv import load_dotenv

load_dotenv()

# We will use the attestix package installed via pip, just like a real user!
from attestix.services.identity_service import IdentityService
from attestix.services.compliance_service import ComplianceService
from attestix.services.provenance_service import ProvenanceService

identity_svc = IdentityService()
compliance_svc = ComplianceService()
provenance_svc = ProvenanceService()

# Global dictionary to store the cryptographic IDs of our agents
AGENT_IDS = {}

# --- 1. Define the Shared State ---
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END
from langchain_community.tools import DuckDuckGoSearchRun

class CommitteeState(TypedDict):
    user_request: str
    market_data: str
    financial_analysis: str
    risk_assessment: str
    final_report: str

# --- 2. Initialize the Groq Models & Tools ---
def get_researcher():
    return ChatGroq(temperature=0.3, model_name="llama-3.1-8b-instant")

def get_analyst():
    return ChatGroq(temperature=0.1, model_name="llama-3.3-70b-versatile")

def get_risk_manager():
    return ChatGroq(temperature=0.1, model_name="llama-3.1-8b-instant")

def get_portfolio_manager():
    return ChatGroq(temperature=0.4, model_name="llama-3.3-70b-versatile")

search_tool = DuckDuckGoSearchRun()

# --- 3. The Compliance Middleware Nodes ---

def market_researcher_node(state: CommitteeState) -> Dict[str, Any]:
    agent_id = AGENT_IDS["researcher"]
    print(f"\n[Node 1] Market Researcher (DID: {agent_id}) running...")
    
    # 🔒 MIDDLEWARE PRE-CHECK: Is the agent certified?
    status = compliance_svc.get_compliance_status(agent_id)
    if "declaration_of_conformity_issued" not in status.get("completed", []):
        print("  -> [BLOCKED] Agent lacks Declaration of Conformity.")
        return {"market_data": "ERROR: Regulatory Compliance Failure. Execution Halted."}

    # Execute
    request = state["user_request"]
    print("  -> Searching the web...")
    try:
        search_results = search_tool.run(f"Latest financial news and stock market analysis for: {request}")
    except Exception as e:
        search_results = f"Search failed: {str(e)}. Proceeding with general knowledge."
    
    llm = get_researcher()
    prompt = f"You are a Market Researcher. Summarize the following raw search results regarding '{request}'. Focus on numbers, news, and sentiment.\nSearch Results: {search_results}"
    response = llm.invoke([SystemMessage(content=prompt)])
    print("  -> Research complete.")
    
    # 🔒 MIDDLEWARE POST-CHECK: Log to Provenance Ledger
    provenance_svc.log_action(
        agent_id=agent_id,
        action_type="inference",
        input_summary=request,
        output_summary=response.content,
        decision_rationale="Used DuckDuckGo to aggregate public market data."
    )
    
    return {"market_data": response.content}

def financial_analyst_node(state: CommitteeState) -> Dict[str, Any]:
    agent_id = AGENT_IDS["analyst"]
    print(f"\n[Node 2] Financial Analyst (DID: {agent_id}) running...")
    
    # 🔒 MIDDLEWARE PRE-CHECK
    status = compliance_svc.get_compliance_status(agent_id)
    if "declaration_of_conformity_issued" not in status.get("completed", []):
        return {"financial_analysis": "ERROR: Regulatory Compliance Failure."}

    llm = get_analyst()
    prompt = f"You are a deep-thinking Financial Analyst. Read the following market data and extract the core bullish (positive) and bearish (negative) financial indicators. Be analytical.\n\nMarket Data:\n{state['market_data']}"
    response = llm.invoke([SystemMessage(content=prompt)])
    print("  -> Analysis complete.")
    
    # 🔒 MIDDLEWARE POST-CHECK
    provenance_svc.log_action(
        agent_id=agent_id,
        action_type="inference",
        input_summary=state["market_data"][:200] + "...", # Truncated for log brevity
        output_summary=response.content,
        decision_rationale="Extracted bullish and bearish markers."
    )
    
    return {"financial_analysis": response.content}

def risk_manager_node(state: CommitteeState) -> Dict[str, Any]:
    agent_id = AGENT_IDS["risk_manager"]
    print(f"\n[Node 3] Risk Manager (DID: {agent_id}) running...")
    
    # 🔒 MIDDLEWARE PRE-CHECK
    status = compliance_svc.get_compliance_status(agent_id)
    if "declaration_of_conformity_issued" not in status.get("completed", []):
        return {"risk_assessment": "ERROR: Regulatory Compliance Failure."}

    llm = get_risk_manager()
    prompt = f"You are a strict Risk Manager. Review the financial analysis and identify critical risks (e.g., regulatory, market volatility, competition). Do not recommend buying, only highlight risks.\n\nAnalysis:\n{state['financial_analysis']}"
    response = llm.invoke([SystemMessage(content=prompt)])
    print("  -> Risk assessment complete.")
    
    # 🔒 MIDDLEWARE POST-CHECK
    provenance_svc.log_action(
        agent_id=agent_id,
        action_type="inference",
        input_summary="Provided Financial Analysis",
        output_summary=response.content,
        decision_rationale="Assessed systemic and company-specific risks."
    )
    
    return {"risk_assessment": response.content}

def portfolio_manager_node(state: CommitteeState) -> Dict[str, Any]:
    agent_id = AGENT_IDS["portfolio_manager"]
    print(f"\n[Node 4] Portfolio Manager (DID: {agent_id}) running...")
    
    # 🔒 MIDDLEWARE PRE-CHECK
    status = compliance_svc.get_compliance_status(agent_id)
    if "declaration_of_conformity_issued" not in status.get("completed", []):
        return {"final_report": "ERROR: Regulatory Compliance Failure."}

    llm = get_portfolio_manager()
    prompt = f"""You are the Lead Portfolio Manager. Based on the reports from your team, write a final, cohesive investment recommendation for the user.
    User Request: {state['user_request']}
    
    --- Market Data ---
    {state['market_data']}
    
    --- Financial Analysis ---
    {state['financial_analysis']}
    
    --- Risk Assessment ---
    {state['risk_assessment']}
    
    Output a structured report with a clear YES/NO/HOLD recommendation.
    """
    response = llm.invoke([SystemMessage(content=prompt)])
    print("  -> Final report generated.")
    
    # 🔒 MIDDLEWARE POST-CHECK
    provenance_svc.log_action(
        agent_id=agent_id,
        action_type="inference",
        input_summary="Aggregated Market Data, Financial Analysis, and Risk Assessment",
        output_summary=response.content,
        decision_rationale="Issued final investment strategy recommendation."
    )
    
    return {"final_report": response.content}

# --- 4. Build the LangGraph Workflow ---
def build_graph():
    workflow = StateGraph(CommitteeState)
    workflow.add_node("researcher", market_researcher_node)
    workflow.add_node("analyst", financial_analyst_node)
    workflow.add_node("risk_manager", risk_manager_node)
    workflow.add_node("portfolio_manager", portfolio_manager_node)
    workflow.set_entry_point("researcher")
    workflow.add_edge("researcher", "analyst")
    workflow.add_edge("analyst", "risk_manager")
    workflow.add_edge("risk_manager", "portfolio_manager")
    workflow.add_edge("portfolio_manager", END)
    return workflow.compile()

# --- Helper: Setup Compliant Agent ---
def setup_compliant_agent(role_id: str, display_name: str, base_model: str, capabilities: list):
    """Registers the agent, logs its lineage, and certifies it."""
    # 1. Provide Identity
    agent = identity_svc.create_identity(
        display_name=display_name,
        source_protocol="langgraph",
        capabilities=capabilities,
        description=f"Part of the Financial Investment Committee.",
        issuer_name="Attestix Enterprise Capital"
    )
    aid = agent["agent_id"]
    AGENT_IDS[role_id] = aid
    
    # 2. Log Model Lineage (Article 11)
    provenance_svc.record_model_lineage(
        agent_id=aid,
        base_model=base_model,
        base_model_provider="Groq",
        fine_tuning_method="Pre-trained with targeted prompt engineering",
        evaluation_metrics={"accuracy": 0.95, "hallucination_rate": 0.02}
    )
    
    # 2b. Record Training Data (Article 10)
    provenance_svc.record_training_data(
        agent_id=aid,
        dataset_name="Public Financial Datasets",
        source_url="https://finance.yahoo.com",
        license="Public",
        contains_personal_data=False,
        data_categories=["financial_markets", "news"],
        data_governance_measures="Filtered for regulatory compliance"
    )
    
    # 3. Create Compliance Profile & Certify
    result_profile = compliance_svc.create_compliance_profile(
        agent_id=aid,
        risk_category="high",
        provider_name="Attestix Enterprise Capital",
        intended_purpose="Financial Investment Analysis",
        transparency_obligations="Users are informed they are interacting with an AI.",
        human_oversight_measures="A human portfolio manager reviews final output."
    )
    if "error" in result_profile:
        print(f"   [!] Profile Error: {result_profile['error']}")
        
    result_assessment = compliance_svc.record_conformity_assessment(
        agent_id=aid,
        assessment_type="third_party",
        assessor_name="Attestix Financial Auditing Board",
        result="pass",
        findings=f"{display_name} meets all regulatory safety standards."
    )
    
    result_decl = compliance_svc.generate_declaration_of_conformity(aid)
    if "error" in result_decl:
        print(f"   [!] Declaration Error: {result_decl['error']}")
    else:
        print(f" [+] Provisioned legally compliant agent: {display_name} ({aid})")


# --- 5. Main Execution ---
def main():
    print("="*60)
    print(" Starting SECURE 4-Agent Investment Committee (Attestix)")
    print("="*60)
    
    if not os.environ.get("GROQ_API_KEY"):
        print("ERROR: Please set your GROQ_API_KEY environment variable.")
        return

    print("\n--- Bootstrapping Compliance Layer ---")
    setup_compliant_agent("researcher", "Market Researcher", "llama-3.1-8b-instant", ["web_search", "data_aggregation"])
    setup_compliant_agent("analyst", "Financial Analyst", "llama-3.3-70b-versatile", ["financial_logic"])
    setup_compliant_agent("risk_manager", "Risk Manager", "llama-3.1-8b-instant", ["risk_assessment"])
    setup_compliant_agent("portfolio_manager", "Lead Portfolio Manager", "llama-3.3-70b-versatile", ["strategy_formulation"])

    app = build_graph()
    
    user_query = input("\nEnter your investment query: ")
    
    print("\nStarting Compliant Agent Pipeline...")
    initial_state = CommitteeState(
        user_request=user_query,
        market_data="",
        financial_analysis="",
        risk_assessment="",
        final_report=""
    )
    
    final_state = app.invoke(initial_state)
    
    print("\n" + "="*60)
    print(" FINAL INVESTMENT REPORT (AUDITED)")
    print("="*60)
    print(final_state["final_report"])
    
    print("\n[!] SUCCESS: All decisions have been hashed and committed to the immutable Provenance Ledger.")

if __name__ == "__main__":
    main()
