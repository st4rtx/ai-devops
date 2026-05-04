"""Registry that maps agent_type -> StageAgent class."""
from app.agents.base import StageAgent
from app.agents.code_review import CodeReviewAgent
from app.agents.planner import PlannerAgent

REGISTRY: dict[str, type[StageAgent]] = {
    "planner": PlannerAgent,
    "code_review": CodeReviewAgent,
    # TODO: register CoderAgent, BuildTestAgent, ReleaseAgent, DeployAgent,
    # OperateAgent, MonitorAgent, FeedbackAgent, ...
}


def get_agent(agent_type: str) -> StageAgent:
    cls = REGISTRY.get(agent_type)
    if not cls:
        raise KeyError(f"Unknown agent type: {agent_type}")
    return cls()
