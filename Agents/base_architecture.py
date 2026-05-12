import os
from dotenv import load_dotenv
load_dotenv()

from typing import TypedDict, Dict, Any
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END
from langchain_community.tools import DuckDuckGoSearchRun

# --- 1. Define the Shared State ---
# This dictionary gets passed sequentially from agent to agent.
class CommitteeState(TypedDict):
    user_request: str
    market_data: str
    financial_analysis: str
    risk_assessment: str
    final_report: str

# --- 2. Initialize the Groq Models ---
# We use 4 different models specialized for their specific tasks
def get_researcher():
    return ChatGroq(temperature=0.3, model_name="llama-3.1-8b-instant")

def get_analyst():
    return ChatGroq(temperature=0.1, model_name="llama-3.3-70b-versatile")

def get_risk_manager():
    return ChatGroq(temperature=0.1, model_name="llama-3.1-8b-instant")

def get_portfolio_manager():
    return ChatGroq(temperature=0.4, model_name="llama-3.3-70b-versatile")

# Initialize tool
search_tool = DuckDuckGoSearchRun()

# --- 3. Define the Agent Nodes ---

def market_researcher_node(state: CommitteeState) -> Dict[str, Any]:
    print("\n[Node 1] Market Researcher (llama-3.1-8b-instant) running...")
    request = state["user_request"]
    
    # Use the search tool to get real data
    print("  -> Searching the web...")
    try:
        search_results = search_tool.run(f"Latest financial news and stock market analysis for: {request}")
    except Exception as e:
        search_results = f"Search failed: {str(e)}. Proceeding with general knowledge."
    
    llm = get_researcher()
    prompt = f"You are a Market Researcher. Summarize the following raw search results regarding '{request}'. Focus on numbers, news, and sentiment.\nSearch Results: {search_results}"
    
    response = llm.invoke([SystemMessage(content=prompt)])
    print("  -> Research complete.")
    
    return {"market_data": response.content}

def financial_analyst_node(state: CommitteeState) -> Dict[str, Any]:
    print("\n[Node 2] Financial Analyst (llama-3.3-70b-versatile) running...")
    
    llm = get_analyst()
    prompt = f"You are a deep-thinking Financial Analyst. Read the following market data and extract the core bullish (positive) and bearish (negative) financial indicators. Be analytical.\n\nMarket Data:\n{state['market_data']}"
    
    response = llm.invoke([SystemMessage(content=prompt)])
    print("  -> Analysis complete.")
    
    return {"financial_analysis": response.content}

def risk_manager_node(state: CommitteeState) -> Dict[str, Any]:
    print("\n[Node 3] Risk Manager (llama-3.1-8b-instant) running...")
    
    llm = get_risk_manager()
    prompt = f"You are a strict Risk Manager. Review the financial analysis and identify critical risks (e.g., regulatory, market volatility, competition). Do not recommend buying, only highlight risks.\n\nAnalysis:\n{state['financial_analysis']}"
    
    response = llm.invoke([SystemMessage(content=prompt)])
    print("  -> Risk assessment complete.")
    
    return {"risk_assessment": response.content}

def portfolio_manager_node(state: CommitteeState) -> Dict[str, Any]:
    print("\n[Node 4] Portfolio Manager (llama-3.3-70b-versatile) running...")
    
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
    
    return {"final_report": response.content}


# --- 4. Build the LangGraph Workflow ---
def build_graph():
    workflow = StateGraph(CommitteeState)
    
    # Add nodes
    workflow.add_node("researcher", market_researcher_node)
    workflow.add_node("analyst", financial_analyst_node)
    workflow.add_node("risk_manager", risk_manager_node)
    workflow.add_node("portfolio_manager", portfolio_manager_node)
    
    # Define execution order
    workflow.set_entry_point("researcher")
    workflow.add_edge("researcher", "analyst")
    workflow.add_edge("analyst", "risk_manager")
    workflow.add_edge("risk_manager", "portfolio_manager")
    workflow.add_edge("portfolio_manager", END)
    
    return workflow.compile()

# --- 5. Main Execution ---
def main():
    print("="*60)
    print(" Starting Base 4-Agent Investment Committee")
    print("="*60)
    
    if not os.environ.get("GROQ_API_KEY"):
        print("ERROR: Please set your GROQ_API_KEY environment variable.")
        print("Set it via terminal: $env:GROQ_API_KEY='gsk_...'")
        return

    app = build_graph()
    
    user_query = input("\nEnter your investment query (e.g., 'Should I invest in Nvidia right now?'): ")
    
    print("\nStarting Agent Pipeline...")
    # Initialize the state
    initial_state = CommitteeState(
        user_request=user_query,
        market_data="",
        financial_analysis="",
        risk_assessment="",
        final_report=""
    )
    
    # Run the graph
    final_state = app.invoke(initial_state)
    
    print("\n" + "="*60)
    print(" FINAL INVESTMENT REPORT")
    print("="*60)
    print(final_state["final_report"])

if __name__ == "__main__":
    main()
