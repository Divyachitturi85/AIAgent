from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import RedirectResponse
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.config import settings, is_google_oauth_configured
from app.core.database import get_db
from app.core.security import create_access_token, create_refresh_token, encrypt_google_tokens
from app.models.user import User
from datetime import datetime
from pydantic import BaseModel
from typing import Optional
import json

router = APIRouter()


def build_google_flow() -> Flow:
    client_config = {
        "web": {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.GOOGLE_REDIRECT_URI],
        }
    }
    flow = Flow.from_client_config(
        client_config,
        scopes=settings.GOOGLE_SCOPES,
        redirect_uri=settings.GOOGLE_REDIRECT_URI,
    )
    return flow


@router.get("/google/login")
async def google_login():
    """Redirect user to Google OAuth consent screen."""
    if not is_google_oauth_configured():
        raise HTTPException(
            status_code=503,
            detail=(
                "Google OAuth not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET "
                "in ai-executive-assistant/.env (see .env.example)."
            ),
        )
    flow = build_google_flow()
    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    return {"auth_url": auth_url, "state": state}


@router.get("/google/callback")
async def google_callback(code: str, state: str, db: AsyncSession = Depends(get_db)):
    """Handle Google OAuth callback, create/update user, return JWT."""
    try:
        flow = build_google_flow()
        flow.fetch_token(code=code)
        creds = flow.credentials

        # Get user info from Google
        user_info_service = build("oauth2", "v2", credentials=creds)
        user_info = user_info_service.userinfo().get().execute()

        # Find or create user
        result = await db.execute(select(User).where(User.email == user_info["email"]))
        user = result.scalar_one_or_none()

        tokens = {
            "access_token": creds.token,
            "refresh_token": creds.refresh_token,
            "token_uri": creds.token_uri,
            "expiry": creds.expiry.isoformat() if creds.expiry else None,
        }

        if not user:
            user = User(
                email=user_info["email"],
                name=user_info.get("name", ""),
                picture=user_info.get("picture", ""),
                google_id=user_info["id"],
                google_tokens=encrypt_google_tokens(tokens),
                last_login=datetime.utcnow(),
            )
            db.add(user)
        else:
            user.google_tokens = encrypt_google_tokens(tokens)
            user.last_login = datetime.utcnow()
            user.name = user_info.get("name", user.name)
            user.picture = user_info.get("picture", user.picture)

        await db.flush()
        user_id = str(user.id)

        access_token = create_access_token(data={"sub": user_id})
        refresh_token = create_refresh_token(data={"sub": user_id})

        # Redirect to frontend with tokens
        redirect_url = f"{settings.FRONTEND_URL}/auth/callback?token={access_token}&refresh={refresh_token}"
        return RedirectResponse(url=redirect_url)

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"OAuth error: {str(e)}")


class RefreshTokenRequest(BaseModel):
    refresh_token: str


@router.post("/refresh")
async def refresh_token(request: RefreshTokenRequest):
    """Exchange refresh token for new access token."""
    from app.core.security import verify_token, create_access_token
    payload = verify_token(request.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    access_token = create_access_token(data={"sub": payload["sub"]})
    return {"access_token": access_token}


@router.get("/me")
async def get_current_user(
    user_id: str = Depends(lambda: None),
    db: AsyncSession = Depends(get_db),
):
    """Get current authenticated user profile."""
    # This is a simplified version; normally uses get_current_user_id dependency
    return {"message": "Authenticated user endpoint"}
