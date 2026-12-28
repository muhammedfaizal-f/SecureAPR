from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User
from ..security import get_current_user
from ..services.orchestrator import Busy, run_pipeline
from ..services.ratelimit import limit_user
from . import projects as api

router = APIRouter(prefix="/projects", tags=["pipeline"])


@router.post("/{project_id}/run", dependencies=[Depends(limit_user("pipeline", 5, 3600))])
def run(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = api.get_owned(db, project_id, user)
    try:
        return run_pipeline(db, user, p)
    except Busy:
        raise HTTPException(409, "Pipeline is already running for this project")