"""Dashboard statistics and activity feed endpoints."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import get_db
from models import ChangeRequest, AuditLog, CABAssignment, Approval, User
from schemas import AuditLogOut
from auth import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/stats")
def get_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Aggregate statistics for the dashboard overview cards."""

    # Count by status
    status_rows = (
        db.query(ChangeRequest.status, func.count(ChangeRequest.id))
        .group_by(ChangeRequest.status)
        .all()
    )
    by_status = {row[0]: row[1] for row in status_rows}

    # Count by type
    type_rows = (
        db.query(ChangeRequest.change_type, func.count(ChangeRequest.id))
        .group_by(ChangeRequest.change_type)
        .all()
    )
    by_type = {row[0]: row[1] for row in type_rows}

    # Pending approvals for the current user
    assigned_ids = [
        a.change_request_id
        for a in db.query(CABAssignment).filter(CABAssignment.user_id == current_user.id).all()
    ]
    voted_ids = {
        a.change_request_id
        for a in db.query(Approval)
        .filter(
            Approval.user_id == current_user.id,
            Approval.change_request_id.in_(assigned_ids) if assigned_ids else False,
        )
        .all()
    }
    pending_my_approval = (
        db.query(ChangeRequest)
        .filter(
            ChangeRequest.id.in_([cid for cid in assigned_ids if cid not in voted_ids]),
            ChangeRequest.status == "Pending Approval",
        )
        .count()
        if assigned_ids
        else 0
    )

    return {
        "total_changes": db.query(ChangeRequest).count(),
        "by_status": by_status,
        "by_type": by_type,
        "pending_my_approval": pending_my_approval,
        "total_users": db.query(User).filter(User.is_active == True).count(),
    }


@router.get("/activity")
def get_activity(
    limit: int = 20,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Return the most recent audit log entries for the activity feed."""
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.change_request_id.isnot(None))  # Only change-related events
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "id": log.id,
            "change_request_id": log.change_request_id,
            "change_title": log.change_request.title if log.change_request else None,
            "user_name": log.user.name if log.user else "System",
            "action": log.action,
            "details": log.details,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]


@router.get("/cab-status/{change_id}")
def get_cab_status(
    change_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Return CAB member approval status for a specific change (for the detail view)."""
    assignments = (
        db.query(CABAssignment)
        .filter(CABAssignment.change_request_id == change_id)
        .all()
    )

    approvals_map = {
        a.user_id: a
        for a in db.query(Approval).filter(Approval.change_request_id == change_id).all()
    }

    return [
        {
            "user_id": a.user_id,
            "user_name": a.user.name,
            "user_email": a.user.email,
            "department": a.user.department,
            "decision": approvals_map[a.user_id].decision if a.user_id in approvals_map else "Pending",
            "reason": approvals_map[a.user_id].reason if a.user_id in approvals_map else None,
            "decided_at": approvals_map[a.user_id].decided_at.isoformat() if a.user_id in approvals_map else None,
        }
        for a in assignments
    ]
