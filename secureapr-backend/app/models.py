from datetime import datetime, timezone
from sqlalchemy import String, DateTime, ForeignKey, Integer, Text, Float, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


def now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    projects: Mapped[list["Project"]] = relationship(back_populates="user")



class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    project_name: Mapped[str] = mapped_column(String(150))
    language: Mapped[str] = mapped_column(String(20), default="Python")
    status: Mapped[str] = mapped_column(String(30), default="Uploaded")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
        
    logs: Mapped[list["AgentLog"]] = relationship(cascade="all, delete-orphan")

    user: Mapped["User"] = relationship(back_populates="projects")

    files: Mapped[list["ProjectFile"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan"
    )

    bugs: Mapped[list["Bug"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan"
    )

    attempts: Mapped[list["RepairAttempt"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )

class RepairAttempt(Base):
    __tablename__ = "repair_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    file_name: Mapped[str] = mapped_column(String(500))
    attempt_number: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20))   # Proposed | Invalid | Rejected | NoChange | Skipped | Error
    summary: Mapped[str] = mapped_column(Text, default="")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision: Mapped[str | None] = mapped_column(String(20), nullable=True)   # pass | retry | manual_review
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    approval: Mapped[str | None] = mapped_column(String(10), nullable=True)   # approved | rejected
    approval_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_code: Mapped[str] = mapped_column(Text)
    patched_code: Mapped[str] = mapped_column(Text)
    patch_text: Mapped[str] = mapped_column(Text, default="")
    work_dir: Mapped[str | None] = mapped_column(Text, nullable=True)
    model: Mapped[str] = mapped_column(String(60), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    test_runs: Mapped[list["TestRun"]] = relationship(cascade="all, delete-orphan")
    approvals: Mapped[list["ApprovalRecord"]] = relationship(cascade="all, delete-orphan")

    project: Mapped["Project"] = relationship(back_populates="attempts")

    
class ApprovalRecord(Base):
    __tablename__ = "approval_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    repair_attempt_id: Mapped[int] = mapped_column(ForeignKey("repair_attempts.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str] = mapped_column(String(10))
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Bug(Base):
    __tablename__ = "bugs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    file_name: Mapped[str] = mapped_column(String(500))
    line_number: Mapped[int] = mapped_column(Integer, default=0)
    category: Mapped[str] = mapped_column(String(30))    # Syntax | Logic | Lint | Security
    severity: Mapped[str] = mapped_column(String(10))    # High | Medium | Low
    description: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(10))      # ast | pylint
    rule: Mapped[str] = mapped_column(String(60), default="")
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    root_cause: Mapped[str | None] = mapped_column(Text, nullable=True)
    analysis_source: Mapped[str | None] = mapped_column(String(10), nullable=True)  # rules | llm
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    project: Mapped["Project"] = relationship(back_populates="bugs")


class ProjectFile(Base):
    __tablename__ = "project_files"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    stored_path: Mapped[str] = mapped_column(Text)
    original_filename: Mapped[str] = mapped_column(String(255))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    checksum: Mapped[str] = mapped_column(String(64))

    project: Mapped["Project"] = relationship(back_populates="files")

class TestRun(Base):
    __tablename__ = "test_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    repair_attempt_id: Mapped[int] = mapped_column(ForeignKey("repair_attempts.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))        # baseline | patched
    outcome: Mapped[str] = mapped_column(String(10))     # passed | failed | no_tests | error | timeout
    total_tests: Mapped[int] = mapped_column(Integer, default=0)
    passed_tests: Mapped[int] = mapped_column(Integer, default=0)
    failed_tests: Mapped[int] = mapped_column(Integer, default=0)
    error_tests: Mapped[int] = mapped_column(Integer, default=0)
    exit_code: Mapped[int] = mapped_column(Integer, default=0)
    duration_s: Mapped[float] = mapped_column(Float, default=0)
    timed_out: Mapped[bool] = mapped_column(Boolean, default=False)
    log: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

class AgentLog(Base):
    __tablename__ = "agent_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), index=True)
    agent_name: Mapped[str] = mapped_column(String(40))
    activity: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10), default="done")
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)