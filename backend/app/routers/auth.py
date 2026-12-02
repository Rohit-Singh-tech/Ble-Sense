from urllib.parse import urlencode
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Request
from fastapi.responses import HTMLResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta, datetime, timezone
from app.database import get_db
from app.models.user import User
from app.schemas.user import UserCreate, UserOut, Token, ForgotPasswordRequest, ResetPasswordRequest, ResendVerificationRequest, VerificationStatusResponse
from app.security import get_password_hash, verify_password, create_access_token, generate_random_token
from app.services.email import send_verification_email, send_password_reset_email
from app.services.tunnel_manager import tunnel_manager
from app.config import settings

router = APIRouter(prefix="/auth", tags=["Authentication"])


async def _failover_auth_request(
    request: Request,
    err: Exception,
    body_bytes: bytes | None = None,
    detail_prefix: str = "Authentication service error"
):
    """Proxy an auth request to the local PC tunnel when the primary cloud DB is unreachable."""
    if tunnel_manager.should_failover():
        proxied = await tunnel_manager.proxy_request(request, body_bytes=body_bytes)
        if proxied is not None:
            return proxied
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"{detail_prefix}: {str(err)}"
    )

@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register_user(
    user_in: UserCreate, 
    background_tasks: BackgroundTasks, 
    request: Request,
    db: Session = Depends(get_db)
):
    """Register a new inactive user and send a verification email."""
    try:
        # Check if username exists
        existing_username = db.query(User).filter(User.username == user_in.username).first()
        if existing_username:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username is already registered."
            )
        
        # Check if email exists
        existing_email = db.query(User).filter(User.email == user_in.email).first()
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email address is already registered."
            )
        
        # Create user object
        hashed_password = get_password_hash(user_in.password)
        verification_token = generate_random_token()
        
        new_user = User(
            username=user_in.username,
            email=user_in.email,
            hashed_password=hashed_password,
            is_active=False,
            is_verified=False,
            is_superuser=False,
            verification_token=verification_token,
            verification_sent_at=datetime.now(timezone.utc)
        )
        
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        
        # Send verification email in the background
        # Verification URL targets the backend verify-email GET endpoint
        verification_url = f"{request.base_url}api/auth/verify-email?token={verification_token}"
        background_tasks.add_task(
            send_verification_email, 
            to_email=new_user.email, 
            username=new_user.username, 
            verification_url=verification_url
        )
        
        return new_user
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        return await _failover_auth_request(
            request, e,
            body_bytes=user_in.model_dump_json().encode("utf-8"),
            detail_prefix="Registration failed"
        )


@router.get("/verify-email", response_class=HTMLResponse)
async def verify_email(token: str, request: Request, db: Session = Depends(get_db)):
    """GET endpoint to verify a user's email address using a token."""
    try:
        user = db.query(User).filter(User.verification_token == token).first()
        if not user:
            return """
        <html>
            <body style="font-family: Arial, sans-serif; text-align: center; margin-top: 50px;">
                <div style="max-width: 500px; margin: auto; padding: 30px; border: 1px solid #ffcccc; border-radius: 8px; background-color: #fff5f5;">
                    <h2 style="color: #d9534f;">❌ Email Verification Failed</h2>
                    <p style="color: #666;">The verification token is invalid or has expired.</p>
                </div>
            </body>
        </html>
        """
        
        # Update user status
        user.is_verified = True
        user.is_active = True
        user.verification_token = None
        db.commit()
        
        return f"""
    <html>
        <body style="font-family: Arial, sans-serif; text-align: center; margin-top: 50px;">
            <div style="max-width: 500px; margin: auto; padding: 30px; border: 1px solid #d6e9c6; border-radius: 8px; background-color: #fcf8e3;">
                <h2 style="color: #3c763d;">✓ Email Verified Successfully!</h2>
                <p style="color: #666;">Hello {user.username}, your email address has been verified. You can now log into the application.</p>
                <div style="margin-top: 20px;">
                    <a href="{settings.FRONTEND_URL}" style="background-color: #3c763d; color: white; padding: 10px 20px; text-decoration: none; border-radius: 5px;">Go to Dashboard</a>
                </div>
            </div>
        </body>
    </html>
    """
    except Exception as e:
        db.rollback()
        return await _failover_auth_request(request, e, detail_prefix="Email verification failed")


@router.post("/login", response_model=Token)
async def login_for_access_token(
    request: Request,
    db: Session = Depends(get_db), 
    form_data: OAuth2PasswordRequestForm = Depends()
):
    """Authenticate a user via username or email and return a JWT access token."""
    try:
        # Find user by username or email
        user = db.query(User).filter(
            (User.username == form_data.username) | (User.email == form_data.username)
        ).first()
        
        if not user or not verify_password(form_data.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Incorrect username, email, or password"
            )
            
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please verify your email to activate your account."
            )
            
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": user.username}, 
            expires_delta=access_token_expires
        )
        
        return {"access_token": access_token, "token_type": "bearer"}
    except HTTPException:
        raise
    except Exception as e:
        form_bytes = urlencode({
            "username": form_data.username,
            "password": form_data.password
        }).encode("utf-8")
        return await _failover_auth_request(
            request, e,
            body_bytes=form_bytes,
            detail_prefix="Login failed"
        )


@router.post("/forgot-password")
async def forgot_password(
    payload: ForgotPasswordRequest, 
    background_tasks: BackgroundTasks, 
    request: Request,
    db: Session = Depends(get_db)
):
    """Generate a password reset token and send reset link to the user."""
    try:
        user = db.query(User).filter(User.email == payload.email).first()
        if user:
            reset_token = generate_random_token()
            user.reset_token = reset_token
            db.commit()
            
            # Reset URL points to the frontend page where user enters new password
            reset_url = f"{settings.FRONTEND_URL}/reset-password?token={reset_token}"
            background_tasks.add_task(
                send_password_reset_email,
                to_email=user.email,
                username=user.username,
                reset_url=reset_url
            )
            
        # We return success message anyway to prevent email harvesting/enumeration
        return {"message": "If the email is registered, a password reset link has been sent."}
    except Exception as e:
        db.rollback()
        return await _failover_auth_request(
            request, e,
            body_bytes=payload.model_dump_json().encode("utf-8"),
            detail_prefix="Forgot password failed"
        )


@router.post("/reset-password")
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    """Reset a user's password using the token sent to their email."""
    try:
        user = db.query(User).filter(User.reset_token == payload.token).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid or expired password reset token."
            )
            
        user.hashed_password = get_password_hash(payload.new_password)
        user.reset_token = None
        db.commit()
        
        return {"message": "Password has been reset successfully."}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        return await _failover_auth_request(
            request, e,
            body_bytes=payload.model_dump_json().encode("utf-8"),
            detail_prefix="Reset password failed"
        )

@router.get("/verification-status", response_model=VerificationStatusResponse)
async def get_verification_status(email: str, request: Request, db: Session = Depends(get_db)):
    """Check the verification status and last sent timestamp of a user by email."""
    print(f"🔍 [DEBUG] get_verification_status endpoint triggered with email: {email}")
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            print(f"❌ [DEBUG] User lookup failed for email: {email} (User not found)")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account registered with this email address."
            )
        print(f"✓ [DEBUG] User found: username={user.username}, email={user.email}, is_verified={user.is_verified}, last_sent_at={user.verification_sent_at}")
        return VerificationStatusResponse(
            email=user.email,
            is_verified=user.is_verified,
            verification_sent_at=user.verification_sent_at
        )
    except HTTPException as he:
        print(f"⚠️ [DEBUG] HTTPException in get_verification_status: {he.status_code} - {he.detail}")
        raise he
    except Exception as e:
        print(f"💥 [DEBUG] Unexpected Exception in get_verification_status: {str(e)}")
        return await _failover_auth_request(request, e, detail_prefix="Internal Server Error in status lookup")

@router.post("/resend-verification")
async def resend_verification(
    payload: ResendVerificationRequest,
    background_tasks: BackgroundTasks,
    req_info: Request,
    db: Session = Depends(get_db)
):
    """Generate a new verification token (disabling old ones) and send a new link."""
    print(f"🔍 [DEBUG] resend_verification endpoint triggered for email: {payload.email}")
    try:
        user = db.query(User).filter(User.email == payload.email).first()
        if not user:
            print(f"❌ [DEBUG] User lookup failed for email: {payload.email} (User not found)")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account registered with this email address."
            )
        
        if user.is_verified:
            print(f"⚠️ [DEBUG] Resend aborted. User '{user.username}' is already verified.")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This account is already verified."
            )
            
        new_token = generate_random_token()
        user.verification_token = new_token
        user.verification_sent_at = datetime.now(timezone.utc)
        db.commit()
        print(f"✓ [DEBUG] Database updated. Generated new token: {new_token}, verification_sent_at: {user.verification_sent_at}")
        
        verification_url = f"{req_info.base_url}api/auth/verify-email?token={new_token}"
        background_tasks.add_task(
            send_verification_email,
            to_email=user.email,
            username=user.username,
            verification_url=verification_url
        )
        print(f"✉️ [DEBUG] Verification email background task enqueued for: {user.email}")
        
        return {
            "message": "Verification link has been resent successfully.",
            "verification_sent_at": user.verification_sent_at
        }
    except HTTPException as he:
        print(f"⚠️ [DEBUG] HTTPException in resend_verification: {he.status_code} - {he.detail}")
        raise he
    except Exception as e:
        db.rollback()
        print(f"💥 [DEBUG] Unexpected Exception in resend_verification: {str(e)}")
        return await _failover_auth_request(
            req_info, e,
            body_bytes=payload.model_dump_json().encode("utf-8"),
            detail_prefix="Internal Server Error in resend process"
        )
