from ..models import AgentLog


def log_event(db, project_id: int, agent: str, activity: str, status: str = "done"):
    db.add(AgentLog(project_id=project_id, agent_name=agent, activity=activity[:500], status=status))