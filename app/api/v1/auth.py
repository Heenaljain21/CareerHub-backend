"""
app/api/v1/auth.py
Authentication API Routes
"""
from fastapi import APIRouter, HTTPException, Depends, status, Response
from app.models.schemas import UserRegister, UserLogin, Token, UserProfile, UserProfileUpdate
from app.services.auth_service import AuthService, get_current_user
from app.core.database import supabase
from datetime import datetime

router = APIRouter()


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserRegister, response: Response):
    """Register a new user"""
    token_data = await AuthService.register_user(
        email=user_data.email,
        password=user_data.password,
        full_name=user_data.full_name,
        role=user_data.role,
        is_anonymous=user_data.is_anonymous
    )
    
    # Set HTTP-only cookie
    response.set_cookie(
        key="access_token",
        value=f"Bearer {token_data['access_token']}",
        httponly=True,
        secure=False,  # Set to True in production with HTTPS
        samesite="lax",
        max_age=3600 * 24 * 7  # 7 days
    )
    
    return token_data


@router.post("/login", response_model=Token)
async def login(credentials: UserLogin, response: Response):
    """Login user"""
    token_data = await AuthService.login_user(
        email=credentials.email,
        password=credentials.password
    )
    
    # Set HTTP-only cookie
    response.set_cookie(
        key="access_token",
        value=f"Bearer {token_data['access_token']}",
        httponly=True,
        secure=False,  # Set to True in production with HTTPS
        samesite="lax",
        max_age=3600 * 24 * 7  # 7 days
    )
    
    return token_data


@router.post("/logout")
async def logout(response: Response):
    """Logout user"""
    response.delete_cookie(key="access_token")
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserProfile)
async def get_current_user_profile(current_user: dict = Depends(get_current_user)):
    """Get current user profile"""
    return current_user


@router.put("/profile", response_model=UserProfile)
async def update_profile(
    profile_data: UserProfileUpdate,
    current_user: dict = Depends(get_current_user)
):
    """Update user profile"""
    update_dict = profile_data.dict(exclude_unset=True)
    update_dict['updated_at'] = datetime.utcnow().isoformat()
    
    result = supabase.table('users').update(update_dict).eq('id', current_user['id']).execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to update profile")
    
    return result.data[0]


@router.delete("/account")
async def delete_account(
    current_user: dict = Depends(get_current_user),
    response: Response = None
):
    """Delete user account"""
    supabase.table('users').delete().eq('id', current_user['id']).execute()
    
    # Clear cookie on account deletion
    if response:
        response.delete_cookie(key="access_token")
    
    return {"message": "Account deleted successfully"}