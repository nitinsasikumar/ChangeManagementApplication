"""Pydantic schemas for request validation and response serialisation."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, field_validator


# ── Auth ────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    # Plain str so .local / .internal test domains are accepted at login
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


# ── Users ────────────────────────────────────────────────────────────────────

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str
    role: str       # "Admin" | "Change Requester" | "CAB Member"
    department: str

    @field_validator("role")
    @classmethod
    def validate_role(cls, v):
        allowed = {"Admin", "Change Requester", "CAB Member"}
        if v not in allowed:
            raise ValueError(f"Role must be one of: {', '.join(allowed)}")
        return v


class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    password: Optional[str] = None
    role: Optional[str] = None
    department: Optional[str] = None
    is_active: Optional[bool] = None


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    department: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Change Requests ──────────────────────────────────────────────────────────

class ChangeCreate(BaseModel):
    title: str
    description: str
    change_type: str    # "Standard" | "Emergency/Critical"
    risk_level: str     # "Low" | "Medium" | "High" | "Critical"
    planned_date: datetime
    cab_member_ids: List[int] = []

    @field_validator("change_type")
    @classmethod
    def validate_change_type(cls, v):
        allowed = {"Standard", "Emergency/Critical"}
        if v not in allowed:
            raise ValueError(f"change_type must be one of: {', '.join(allowed)}")
        return v

    @field_validator("risk_level")
    @classmethod
    def validate_risk_level(cls, v):
        allowed = {"Low", "Medium", "High", "Critical"}
        if v not in allowed:
            raise ValueError(f"risk_level must be one of: {', '.join(allowed)}")
        return v


class ChangeUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    change_type: Optional[str] = None
    risk_level: Optional[str] = None
    planned_date: Optional[datetime] = None


class CABAssignmentOut(BaseModel):
    id: int
    user: UserOut
    assigned_at: datetime

    model_config = {"from_attributes": True}


class ApprovalOut(BaseModel):
    id: int
    user: UserOut
    decision: str
    reason: Optional[str]
    decided_at: datetime

    model_config = {"from_attributes": True}


class AuditLogOut(BaseModel):
    id: int
    user: Optional[UserOut]
    action: str
    details: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class ChangeOut(BaseModel):
    id: int
    title: str
    description: str
    change_type: str
    risk_level: str
    planned_date: datetime
    status: str
    requester: UserOut
    ai_classification: Optional[str]
    ai_risk_flags: Optional[str]
    ai_reasoning: Optional[str]
    created_at: datetime
    updated_at: datetime
    cab_assignments: List[CABAssignmentOut] = []
    approvals: List[ApprovalOut] = []
    audit_logs: List[AuditLogOut] = []

    model_config = {"from_attributes": True}


class ChangeSummary(BaseModel):
    """Lightweight version for list views — excludes heavy nested data."""
    id: int
    title: str
    change_type: str
    risk_level: str
    planned_date: datetime
    status: str
    requester: UserOut
    created_at: datetime
    cab_count: int = 0
    approval_count: int = 0

    model_config = {"from_attributes": True}


# ── Approvals ────────────────────────────────────────────────────────────────

class VoteRequest(BaseModel):
    decision: str       # "Approved" | "Rejected"
    reason: Optional[str] = None

    @field_validator("decision")
    @classmethod
    def validate_decision(cls, v):
        if v not in {"Approved", "Rejected"}:
            raise ValueError("decision must be 'Approved' or 'Rejected'")
        return v

    @field_validator("reason")
    @classmethod
    def reason_required_for_rejection(cls, v, info):
        if info.data.get("decision") == "Rejected" and not v:
            raise ValueError("A reason is required when rejecting a change request")
        return v


class AssignCABRequest(BaseModel):
    cab_member_ids: List[int]


# ── AI ───────────────────────────────────────────────────────────────────────

class AIAnalysisRequest(BaseModel):
    title: str
    description: str
    risk_level: str


class AIAnalysisResponse(BaseModel):
    suggested_classification: str
    reasoning: str
    risk_flags: List[str]


# ── Dashboard ────────────────────────────────────────────────────────────────

class DashboardStats(BaseModel):
    total_changes: int
    by_status: dict
    by_type: dict
    pending_my_approval: int
    recent_activity: List[AuditLogOut]


# Allow forward references
TokenResponse.model_rebuild()
