"""Planner agent — turns a feature request into an executable plan.

This is a minimal example showing the LangGraph pattern. Real LLM calls and
tools (Jira/Linear/GitHub) will be wired in subsequent phases.
"""
from typing import Any

from langgraph.graph import END, StateGraph

from app.agents.base import AgentState, StageAgent


async def understand_request(state: AgentState) -> dict[str, Any]:
    feature = state.get("input", {}).get("feature", "<empty>")
    return {"plan": [f"Analyze feature: {feature}"]}


async def draft_plan(state: AgentState) -> dict[str, Any]:
    plan = state.get("plan", []) + [
        "Break feature into tasks",
        "Estimate effort",
        "Identify risks",
        "Propose milestones",
    ]
    return {"plan": plan}


async def finalize(state: AgentState) -> dict[str, Any]:
    return {
        "result": {
            "tasks": state.get("plan", []),
            "summary": "Plan ready for review.",
        }
    }


class PlannerAgent(StageAgent):
    name = "planner"
    description = "Turns a feature request into an actionable plan."

    def build_graph(self):
        g = StateGraph(AgentState)
        g.add_node("understand", understand_request)
        g.add_node("draft", draft_plan)
        g.add_node("finalize", finalize)
        g.set_entry_point("understand")
        g.add_edge("understand", "draft")
        g.add_edge("draft", "finalize")
        g.add_edge("finalize", END)
        return g.compile()
