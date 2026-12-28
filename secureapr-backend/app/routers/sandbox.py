from fastapi import APIRouter, Depends, HTTPException
from ..models import User
from ..security import get_current_user
from ..services.sandbox import docker_status, selftest

router = APIRouter(prefix="/sandbox", tags=["sandbox"])


@router.get("/status")
def status(user: User = Depends(get_current_user)):
    return docker_status()


@router.post("/selftest")
def run_selftest(user: User = Depends(get_current_user)):
    s = docker_status()
    if not (s["docker_available"] and s["image_ready"]):
        raise HTTPException(503, s["detail"])
    return {"checks": selftest()}