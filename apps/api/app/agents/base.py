"""Base abstractions shared by all DevOps stage agents."""
from abc import ABC, abstractmethod
from typing import Any, TypedDict

import structlog

logger = structlog.get_logger()


class AgentState(TypedDict, total=False):
    tenant_id: str
    run_id: str
    input: dict[str, Any]
    plan: list[str]
    actions_taken: list[dict[str, Any]]
    result: dict[str, Any]
    error: str | None


class StageAgent(ABC):
    """Base class for every DevOps stage agent (Plan, Code, Build, ...)."""

    name: str = "abstract"
    description: str = ""

    @abstractmethod
    def build_graph(self):
        """Return a compiled LangGraph StateGraph."""

    async def run(self, state: AgentState) -> AgentState:
        graph = self.build_graph()
        logger.info("agent_run_start", agent=self.name, tenant_id=state.get("tenant_id"))
        result = await graph.ainvoke(state)
        logger.info("agent_run_end", agent=self.name)
        return result
