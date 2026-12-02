from datetime import datetime, timezone
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import text
from sqlalchemy.orm import Session
from jose import JWTError, jwt
from app.database import get_db
from app.models.user import User
from app.security import decode_access_token
from app.schemas.user import TokenPayload
from app.services.tunnel_manager import tunnel_manager

# Configures OAuth2 Password Flow. The endpoint returning the token is /api/auth/login
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")

async def _fetch_user_via_tunnel(token: str, credentials_exception: HTTPException) -> User:
    """Resolve authenticated user via local PC tunnel when primary cloud DB is unreachable."""
    user_data = await tunnel_manager.proxy_get(
        "/api/users/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    if not isinstance(user_data, dict):
        raise credentials_exception
    created_at_raw = user_data.get("created_at")
    verif_raw = user_data.get("verification_sent_at")
    return User(
        id=user_data["id"],
        username=user_data["username"],
        email=user_data["email"],
        hashed_password="",
        is_active=user_data.get("is_active", True),
        is_verified=user_data.get("is_verified", True),
        is_superuser=user_data.get("is_superuser", False),
        created_at=datetime.fromisoformat(created_at_raw) if isinstance(created_at_raw, str) else datetime.now(timezone.utc),
        verification_sent_at=datetime.fromisoformat(verif_raw) if isinstance(verif_raw, str) else None
    )

async def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    token: str = Depends(oauth2_scheme)
) -> User:
    """Dependency to extract and validate the current logged-in user from the JWT token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if payload is None:
        # If Render DB is unreachable and token was issued by Local PC (e.g. different SECRET_KEY), delegate to Local PC
        if tunnel_manager.should_failover():
            try:
                db.execute(text("SELECT 1"))
            except Exception:
                return await _fetch_user_via_tunnel(token, credentials_exception)
        raise credentials_exception

    username: str = payload.get("sub")
    if username is None:
        raise credentials_exception

    token_data = TokenPayload(sub=username)
    try:
        user = db.query(User).filter(User.username == token_data.sub).first()
    except Exception:
        if tunnel_manager.should_failover():
            return await _fetch_user_via_tunnel(token, credentials_exception)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Primary authentication database unreachable and no local backup tunnel active."
        )

    if user is None:
        raise credentials_exception

    return user

def get_current_active_user(
    current_user: User = Depends(get_current_user)
) -> User:
    """Dependency to check if the authenticated user is active."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Inactive user. Please verify your email first."
        )
    return current_user

def get_current_active_superuser(
    current_user: User = Depends(get_current_active_user)
) -> User:
    """Dependency to check if the authenticated user is an administrator."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The user does not have enough privileges (Admin only)"
        )
    return current_user
