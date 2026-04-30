"""Change request CRUD, submission, CAB assignment, and status transitions."""
import json
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import ChangeRequest, CABAssignment, Approval, AuditLog, User
from schemas import ChangeCreate, ChangeUpdate, ChangeOut, ChangeSummary, AssignCABRequest
from auth import get_current_user
from services import email_service

router = APIRouter(prefix="/api/changes", tags=["Changes"])


def _require_draft(change: ChangeRequest):
    if change.status != "Draft":
        raise HTTPException(status_code=400, detail="Only Draft changes can be edited")


def _check_ownership_or_admin(change: ChangeRequest, user: User):
    if change.requester_id != user.id and user.role != "Admin":
        raise HTTPException(status_code=403, detail="Not authorised to modify this change request")


def _to_summary(change: ChangeRequest) -> dict:
    return {
        **{c.key: getattr(change, c.key) for c in change.__table__.columns},
        "requester": change.requester,
        "cab_count": len(change.cab_assignments),
        "approval_count": len(change.approvals),
    }


@router.get("", response_model=List[ChangeSummary])
def list_changes(
    status_filter: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List change requests. CAB members see all; requesters see their own plus any they're assigned to."""
    q = db.query(ChangeRequest)

    if status_filter:
        q = q.filter(ChangeRequest.status == status_filter)

    if current_user.role == "Change Requester":
        # Show own changes + changes where they're a CAB member
        own_ids = [c.id for c in db.query(ChangeRequest).filter(ChangeRequest.requester_id == current_user.id)]
        cab_ids = [a.change_request_id for a in db.query(CABAssignment).filter(CABAssignment.user_id == current_user.id)]
        visible_ids = list(set(own_ids + cab_ids))
        q = q.filter(ChangeRequest.id.in_(visible_ids))

    changes = q.order_by(ChangeRequest.created_at.desc()).all()

    return [
        ChangeSummary(
            id=c.id,
            title=c.title,
            change_type=c.change_type,
            risk_level=c.risk_level,
            planned_date=c.planned_date,
            status=c.status,
            requester=c.requester,
            created_at=c.created_at,
            cab_count=len(c.cab_assignments),
            approval_count=len(c.approvals),
        )
        for c in changes
    ]


@router.post("", response_model=ChangeOut, status_code=status.HTTP_201_CREATED)
def create_change(
    payload: ChangeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new change request (saved as Draft)."""
    change = ChangeRequest(
        title=payload.title,
        description=payload.description,
        change_type=payload.change_type,
        risk_level=payload.risk_level,
        planned_date=payload.planned_date,
        requester_id=current_user.id,
        status="Draft",
    )
    db.add(change)
    db.flush()  # Get the ID before adding relationships

    # Assign CAB members if provided
    _assign_cab_members(change, payload.cab_member_ids, db, current_user)

    db.add(AuditLog(
        change_request_id=change.id,
        user_id=current_user.id,
        action="CREATED",
        details=f"Change request created as Draft by {current_user.name}",
    ))

    db.commit()
    db.refresh(change)
    return change


@router.get("/{change_id}", response_model=ChangeOut)
def get_change(
    change_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    change = db.query(ChangeRequest).filter(ChangeRequest.id == change_id).first()
    if not change:
        raise HTTPException(status_code=404, detail="Change request not found")
    return change


@router.put("/{change_id}", response_model=ChangeOut)
def update_change(
    change_id: int,
    payload: ChangeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a Draft change request."""
    change = db.query(ChangeRequest).filter(ChangeRequest.id == change_id).first()
    if not change:
        raise HTTPException(status_code=404, detail="Change request not found")

    _require_draft(change)
    _check_ownership_or_admin(change, current_user)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(change, field, value)
    change.updated_at = datetime.utcnow()

    db.add(AuditLog(
        change_request_id=change.id,
        user_id=current_user.id,
        action="UPDATED",
        details=f"Fields updated: {list(update_data.keys())}",
    ))
    db.commit()
    db.refresh(change)
    return change


@router.post("/{change_id}/submit", response_model=ChangeOut)
def submit_change(
    change_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Submit a Draft change for CAB approval → status becomes 'Pending Approval'."""
    change = db.query(ChangeRequest).filter(ChangeRequest.id == change_id).first()
    if not change:
        raise HTTPException(status_code=404, detail="Change request not found")

    _require_draft(change)
    _check_ownership_or_admin(change, current_user)

    if not change.cab_assignments:
        raise HTTPException(status_code=400, detail="At least one CAB member must be assigned before submitting")

    change.status = "Pending Approval"
    change.updated_at = datetime.utcnow()

    db.add(AuditLog(
        change_request_id=change.id,
        user_id=current_user.id,
        action="SUBMITTED",
        details=f"Submitted for CAB approval by {current_user.name}",
    ))
    db.commit()
    db.refresh(change)

    # Notify all assigned CAB members
    cab_emails = [a.user.email for a in change.cab_assignments if a.user.is_active]
    if cab_emails:
        email_service.send_cab_review_request(
            to_emails=cab_emails,
            change_title=change.title,
            change_id=change.id,
            requester_name=current_user.name,
            change_type=change.change_type,
            risk_level=change.risk_level,
        )

    return change


@router.post("/{change_id}/implement", response_model=ChangeOut)
def mark_implemented(
    change_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Mark an Approved change as Implemented."""
    change = db.query(ChangeRequest).filter(ChangeRequest.id == change_id).first()
    if not change:
        raise HTTPException(status_code=404, detail="Change request not found")

    if change.status != "Approved":
        raise HTTPException(status_code=400, detail="Only Approved changes can be marked as Implemented")

    _check_ownership_or_admin(change, current_user)

    change.status = "Implemented"
    change.updated_at = datetime.utcnow()

    db.add(AuditLog(
        change_request_id=change.id,
        user_id=current_user.id,
        action="IMPLEMENTED",
        details=f"Marked as Implemented by {current_user.name}",
    ))
    db.commit()
    db.refresh(change)
    return change


@router.post("/{change_id}/assign-cab", response_model=ChangeOut)
def assign_cab_members(
    change_id: int,
    payload: AssignCABRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Assign (or replace) CAB members on a Draft change request."""
    change = db.query(ChangeRequest).filter(ChangeRequest.id == change_id).first()
    if not change:
        raise HTTPException(status_code=404, detail="Change request not found")

    _require_draft(change)
    _check_ownership_or_admin(change, current_user)

    # Remove existing assignments
    db.query(CABAssignment).filter(CABAssignment.change_request_id == change_id).delete()
    db.flush()

    _assign_cab_members(change, payload.cab_member_ids, db, current_user)

    db.add(AuditLog(
        change_request_id=change.id,
        user_id=current_user.id,
        action="CAB_ASSIGNED",
        details=f"CAB members reassigned: IDs {payload.cab_member_ids}",
    ))
    db.commit()
    db.refresh(change)
    return change


@router.post("/{change_id}/ai-analyze")
def ai_analyze(
    change_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Run AI analysis on an existing change request and save the results."""
    from services.ai_service import analyze_change_request

    change = db.query(ChangeRequest).filter(ChangeRequest.id == change_id).first()
    if not change:
        raise HTTPException(status_code=404, detail="Change request not found")

    result = analyze_change_request(change.title, change.description, change.risk_level)

    change.ai_classification = result.get("suggested_classification")
    change.ai_reasoning = result.get("reasoning")
    change.ai_risk_flags = json.dumps(result.get("risk_flags", []))
    change.updated_at = datetime.utcnow()

    db.add(AuditLog(
        change_request_id=change.id,
        user_id=current_user.id,
        action="AI_ANALYZED",
        details=f"AI suggested: {change.ai_classification}",
    ))
    db.commit()
    db.refresh(change)
    return {
        "suggested_classification": change.ai_classification,
        "reasoning": change.ai_reasoning,
        "risk_flags": json.loads(change.ai_risk_flags or "[]"),
    }


# ── Internal helpers ─────────────────────────────────────────────────────────

def _assign_cab_members(
    change: ChangeRequest,
    cab_member_ids: List[int],
    db: Session,
    current_user: User,
):
    """Validate and attach CAB members to a change request."""
    for user_id in cab_member_ids:
        cab_user = db.query(User).filter(
            User.id == user_id,
            User.role == "CAB Member",
            User.is_active == True,
        ).first()
        if not cab_user:
            raise HTTPException(
                status_code=400,
                detail=f"User {user_id} is not an active CAB Member",
            )
        assignment = CABAssignment(
            change_request_id=change.id,
            user_id=user_id,
        )
        db.add(assignment)
