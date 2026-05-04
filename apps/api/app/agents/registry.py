"""Registry that maps agent_type -> StageAgent class."""
from app.agents.base import StageAgent
from app.agents.build_test import BuildTestAgent
from app.agents.code_review import CodeReviewAgent
from app.agents.deploy import DeployAgent
from app.agents.incident import IncidentAgent
from app.agents.monitor import MonitorAgent
from app.agents.planner import PlannerAgent

REGISTRY: dict[str, type[StageAgent]] = {
    "planner": PlannerAgent,
    "code_review": CodeReviewAgent,
    "build_test": BuildTestAgent,
    "deploy": DeployAgent,
    "monitor": MonitorAgent,
    "incident": IncidentAgent,
}


def get_agent(agent_type: str) -> StageAgent:
    cls = REGISTRY.get(agent_type)
    if not cls:
        raise KeyError(f"Unknown agent type: {agent_type}")
    return cls()
