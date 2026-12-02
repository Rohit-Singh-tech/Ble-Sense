from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from typing import List
from app.database import get_db
from app.models.user import User
from app.schemas.user import UserOut, ChangePasswordRequest
from app.security import get_password_hash, verify_password
from app.routers.deps import get_current_active_user, get_current_active_superuser
from app.services.tunnel_manager import tunnel_manager

router = APIRouter(prefix="/users", tags=["Users & Management"])

@router.get("/me", response_model=UserOut)
def get_current_user_profile(
    current_user: User = Depends(get_current_active_user)
):
    """Retrieve the current authenticated user's profile details."""
    return current_user


@router.post("/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Change the logged-in user's password."""
    try:
        db_user = db.query(User).filter(User.id == current_user.id).first()
        if not db_user or not verify_password(payload.old_password, db_user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Incorrect current password."
            )

        db_user.hashed_password = get_password_hash(payload.new_password)
        db.commit()

        return {"message": "Password changed successfully."}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        if tunnel_manager.should_failover():
            proxied = await tunnel_manager.proxy_request(request, body_bytes=payload.model_dump_json().encode("utf-8"))
            if proxied is not None:
                return proxied
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to change password: {str(e)}"
        )


@router.get("/", response_model=List[UserOut])
async def get_all_users(
    request: Request,
    current_user: User = Depends(get_current_active_superuser),
    db: Session = Depends(get_db)
):
    """List all registered users in the system (Admin only)."""
    try:
        users = db.query(User).all()
        return users
    except Exception as e:
        if tunnel_manager.should_failover():
            auth_header = request.headers.get("authorization")
            proxied = await tunnel_manager.proxy_get(
                request.url.path,
                headers={"Authorization": auth_header} if auth_header else None
            )
            if proxied is not None:
                return proxied
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list users: {str(e)}"
        )


@router.post("/{user_id}/promote")
async def promote_user_to_admin(
    user_id: int,
    request: Request,
    current_user: User = Depends(get_current_active_superuser),
    db: Session = Depends(get_db)
):
    """Promote a specific user to administrator privileges (Admin only)."""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You are already an administrator."
        )

    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found."
            )

        user.is_superuser = True
        user.is_active = True
        user.is_verified = True
        db.commit()

        return {"message": f"User '{user.username}' has been promoted to administrator."}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        if tunnel_manager.should_failover():
            proxied = await tunnel_manager.proxy_request(request)
            if proxied is not None:
                return proxied
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to promote user: {str(e)}"
        )


@router.delete("/{user_id}", status_code=status.HTTP_200_OK)
async def delete_user(
    user_id: int,
    request: Request,
    current_user: User = Depends(get_current_active_superuser),
    db: Session = Depends(get_db)
):
    """Delete a user account by ID (Admin only)."""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own administrator account."
        )

    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found."
            )

        db.delete(user)
        db.commit()

        return {"message": f"User '{user.username}' has been deleted successfully."}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        if tunnel_manager.should_failover():
            proxied = await tunnel_manager.proxy_request(request)
            if proxied is not None:
                return proxied
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete user: {str(e)}"
        )
