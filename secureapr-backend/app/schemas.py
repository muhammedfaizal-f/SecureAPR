from datetime import datetime
from pydantic import BaseModel, EmailStr, Field
from typing import Literal 


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: EmailStr
    created_at: datetime
    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

class ProjectFileOut(BaseModel):
    id: int
    original_filename: str
    size_bytes: int
    checksum: str
    model_config = {"from_attributes": True}


class ProjectOut(BaseModel):
    id: int
    project_name: str
    language: str
    status: str
    created_at: datetime
    file_count: int = 0
    model_config = {"from_attributes": True}
    bug_count: int = 0

class BugOut(BaseModel):
    id: int
    file_name: str
    line_number: int
    category: str
    severity: str
    description: str
    source: str
    rule: str
    explanation: str | None = None
    root_cause: str | None = None
    analysis_source: str | None = None
    model_config = {"from_attributes": True}


class ScanOut(BaseModel):
    status: str
    bug_count: int
    warnings: list[str] = []
    bugs: list[BugOut] = []


class ProjectDetailOut(ProjectOut):
    files: list[ProjectFileOut] = []

class RepairOut(BaseModel):
    id: int
    file_name: str
    attempt_number: int
    status: str
    summary: str
    note: str | None = None
    decision: str | None = None
    decision_reason: str | None = None
    approval: str | None = None
    approval_comment: str | None = None
    original_code: str
    patched_code: str
    patch_text: str
    created_at: datetime
    model_config = {"from_attributes": True}

class TestRunOut(BaseModel):
    id: int
    repair_attempt_id: int
    kind: str
    outcome: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    error_tests: int
    exit_code: int
    duration_s: float
    timed_out: bool
    log: str
    created_at: datetime
    model_config = {"from_attributes": True}

class ApprovalIn(BaseModel):
    decision: Literal["approved", "rejected"]
    comment: str | None = Field(default=None, max_length=500)

class ReportRow(BaseModel):
    id: int
    project_name: str
    status: str
    created_at: datetime
    bug_count: int
    attempts: int
    approved: int
    last_decision: str | None = None