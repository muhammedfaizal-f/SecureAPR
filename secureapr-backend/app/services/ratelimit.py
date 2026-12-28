import time
from collections import defaultdict, deque
from fastapi import Depends, HTTPException, Request
from ..config import settings
from ..security import get_current_user

_hits: dict[str, deque] = defaultdict(deque)


def _check(key: str, limit: int, window: int):
    if not settings.RATE_LIMITS_ENABLED:
        return
    now = time.monotonic()
    q = _hits[key]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        retry = int(window - (now - q[0])) + 1
        raise HTTPException(429, "Too many requests. Try again later.", headers={"Retry-After": str(retry)})
    q.append(now)


def limit_ip(name: str, limit: int, window: int):
    def dep(request: Request):
        _check(f"{name}:{request.client.host if request.client else 'unknown'}", limit, window)
    return dep


def limit_user(name: str, limit: int, window: int):
    def dep(user=Depends(get_current_user)):
        _check(f"{name}:{user.id}", limit, window)
    return dep