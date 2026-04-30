"""CAB approval workflow — vote on changes, check pending queue."""
from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import ChangeRequest, CABAssignment, Approval, AuditLog, User
from schemas import VoteRequest, ApprovalOut, ChangeSummary
from auth import get_current_user
from services import email_service

router = APIRouter(prefix="/api", tags=["Approvals"])


@router.get("/approvals/pending", response_model=List[ChangeSummary])
def get_pending_approvals(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return changes assigned to the current user that still need a vote."""
    # Get IDs of changes where the user is assigned
    assigned_ids = [
        a.change_request_id
        for a in db.query(CABAssignment).filter(CABAssignment.user_id == current_user.id).all()
    ]

    if not assigned_ids:
        return []

    # Exclude changes where this user has already voted
    voted_ids = {
        a.change_request_id
        for a in db.query(Approval).filter(
            Approval.user_id == current_user.id,
            Approval.change_request_id.in_(assigned_ids),
        ).all()
    }

    pending_ids = [cid for cid in assigned_ids if cid not in voted_ids]

    changes = (
        db.query(ChangeRequest)
        .filter(
            ChangeRequest.id.in_(pending_ids),
            ChangeRequest.status == "Pending Approval",
        )
        .order_by(ChangeRequest.created_at.asc())
        .all()
    )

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


@router.post("/changes/{change_id}/vote", response_model=ApprovalOut)
def submit_vote(
    change_id: int,
    payload: VoteRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Submit an Approve or Reject decision for a change request."""
    change = db.query(ChangeRequest).filter(ChangeRequest.id == change_id).first()
    if not change:
        raise HTTPException(status_code=404, detail="Change request not found")

    if change.status != "Pending Approval":
        raise HTTPException(status_code=400, detail="Change is not pending approval")

    # Verify the current user is actually assigned to this change
    assignment = (
        db.query(CABAssignment)
        .filter(CABAssignment.change_request_id == change_id, CABAssignment.user_id == current_user.id)
        .first()
    )
    if not assignment:
        raise HTTPException(status_code=403, detail="You are not assigned as a CAB reviewer for this change")

    # Prevent double-voting
    existing = (
        db.query(Approval)
        .filter(Approval.change_request_id == change_id, Approval.user_id == current_user.id)
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="You have already submitted a decision for this change")

    # Reject requires a reason (validated in schema, but double-check here)
    if payload.decision == "Rejected" and not payload.reason:
        raise HTTPException(status_code=400, detail="A rejection reason is required")

    approval = Approval(
        change_request_id=change_id,
        user_id=current_user.id,
        decision=payload.decision,
        reason=payload.reason,
    )
    db.add(approval)

    db.add(AuditLog(
        change_request_id=change_id,
        user_id=current_user.id,
        action=f"VOTE_{payload.decision.upper()}",
        details=f"{current_user.name} voted {payload.decision}"
                + (f": {payload.reason}" if payload.reason else ""),
    ))
    db.flush()

    # Evaluate overall outcome
    _evaluate_outcome(change, db, current_user)

    db.commit()
    db.refresh(approval)
    return approval


# ── Helper ───────────────────────────────────────────────────────────────────

def _evaluate_outcome(change: ChangeRequest, db: Session, voter: User):
    """
    After each vote, check whether the overall decision is now determined:
      - ANY rejection   → change is Rejected immediately
      - ALL approved    → change is Approved
      - Still waiting   → no status change
    """
    all_assignments = db.query(CABAssignment).filter(
        CABAssignment.change_request_id == change.id
    ).all()

    all_approvals = db.query(Approval).filter(
        Approval.change_request_id == change.id
    ).all()

    total_assigned = len(all_assignments)
    decisions = {a.decision for a in all_approvals}
    vote_count = len(all_approvals)

    if "Rejected" in decisions:
        # One rejection is enough to reject the whole change
        change.status = "Rejected"
        change.updated_at = datetime.utcnow()
        rejection = next(a for a in all_approvals if a.decision == "Rejected")

        db.add(AuditLog(
            change_request_id=change.id,
            user_id=None,
            action="STATUS_REJECTED",
            details=f"Change rejected by {voter.name}",
        ))

        # Notify requester
        email_service.send_decision_notification(
            to_email=change.requester.email,
            requester_name=change.requester.name,
            change_title=change.title,
            change_id=change.id,
            decision="Rejected",
            reason=rejection.reason or "",
        )

    elif vote_count >= total_assigned and total_assigned > 0:
        # All assigned members have voted and all approved
        change.status = "Approved"
        change.updated_at = datetime.utcnow()

        db.add(AuditLog(
            change_request_id=change.id,
            user_id=None,
            action="STATUS_APPROVED",
            details=f"All {total_assigned} CAB member(s) approved",
        ))

        # Notify requester
        email_service.send_decision_notification(
            to_email=change.requester.email,
            requester_name=change.requester.name,
            change_title=change.title,
            change_id=change.id,
            decision="Approved",
        )
