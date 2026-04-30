"""SQLAlchemy ORM models for all application entities."""
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Text, DateTime, Boolean, ForeignKey, UniqueConstraint
)
from sqlalchemy.orm import relationship

from database import Base


class User(Base):
    """Application user — can be Admin, Change Requester, or CAB Member."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(200), unique=True, nullable=False, index=True)
    password_hash = Column(String(200), nullable=False)
    # Values: "Admin" | "Change Requester" | "CAB Member"
    role = Column(String(50), nullable=False)
    department = Column(String(100), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    change_requests = relationship("ChangeRequest", back_populates="requester", foreign_keys="ChangeRequest.requester_id")
    cab_assignments = relationship("CABAssignment", back_populates="user")
    approvals = relationship("Approval", back_populates="user")
    audit_logs = relationship("AuditLog", back_populates="user")


class ChangeRequest(Base):
    """A cybersecurity change request moving through the approval workflow."""
    __tablename__ = "change_requests"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    # Values: "Standard" | "Emergency/Critical"
    change_type = Column(String(50), nullable=False, default="Standard")
    # Values: "Low" | "Medium" | "High" | "Critical"
    risk_level = Column(String(50), nullable=False, default="Low")
    planned_date = Column(DateTime, nullable=False)
    # Values: "Draft" | "Pending Approval" | "Approved" | "Rejected" | "Implemented"
    status = Column(String(50), nullable=False, default="Draft")

    requester_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    # AI analysis results stored as text
    ai_classification = Column(String(50), nullable=True)
    # JSON string of risk flags list
    ai_risk_flags = Column(Text, nullable=True)
    ai_reasoning = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    # Tracks when the last reminder email was sent (for scheduler)
    last_reminder_sent = Column(DateTime, nullable=True)

    # Relationships
    requester = relationship("User", back_populates="change_requests", foreign_keys=[requester_id])
    cab_assignments = relationship("CABAssignment", back_populates="change_request", cascade="all, delete-orphan")
    approvals = relationship("Approval", back_populates="change_request", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="change_request", cascade="all, delete-orphan")


class CABAssignment(Base):
    """Links a CAB Member to a Change Request for review."""
    __tablename__ = "cab_assignments"
    __table_args__ = (
        UniqueConstraint("change_request_id", "user_id", name="uq_cab_assignment"),
    )

    id = Column(Integer, primary_key=True, index=True)
    change_request_id = Column(Integer, ForeignKey("change_requests.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    assigned_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    change_request = relationship("ChangeRequest", back_populates="cab_assignments")
    user = relationship("User", back_populates="cab_assignments")


class Approval(Base):
    """Records a CAB member's approval or rejection decision."""
    __tablename__ = "approvals"
    __table_args__ = (
        UniqueConstraint("change_request_id", "user_id", name="uq_approval"),
    )

    id = Column(Integer, primary_key=True, index=True)
    change_request_id = Column(Integer, ForeignKey("change_requests.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    # Values: "Approved" | "Rejected"
    decision = Column(String(50), nullable=False)
    # Required when decision == "Rejected"
    reason = Column(Text, nullable=True)
    decided_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    change_request = relationship("ChangeRequest", back_populates="approvals")
    user = relationship("User", back_populates="approvals")


class AuditLog(Base):
    """Immutable audit trail — every significant action on a change request."""
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    change_request_id = Column(Integer, ForeignKey("change_requests.id"), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String(100), nullable=False)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    change_request = relationship("ChangeRequest", back_populates="audit_logs")
    user = relationship("User", back_populates="audit_logs")
