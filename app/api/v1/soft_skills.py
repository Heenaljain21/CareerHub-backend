"""
app/api/v1/soft_skills.py
Soft Skills Training API Routes
"""

from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from typing import Optional
from app.models.schemas import GDSessionCreate, GDResponse
from app.services.auth_service import get_current_user
from app.services.soft_skills_service import soft_skills_service
from app.core.config import settings
from app.core.database import supabase
import os
import shutil

router = APIRouter()


# Group Discussion Routes
@router.post("/gd/sessions")
async def create_gd_session(
    session_data: GDSessionCreate,
    current_user: dict = Depends(get_current_user)
):
    """Create a new Group Discussion session"""
    
    try:
        session = await soft_skills_service.create_gd_session(
            user_id=current_user['id'],
            topic=session_data.topic,
            participant_count=session_data.participant_count
        )
        
        return session
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/gd/sessions/{session_id}/respond")
async def submit_gd_response(
    session_id: str,
    user_response: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Submit response in GD session"""
    
    try:
        result = await soft_skills_service.submit_gd_response(
            session_id=session_id,
            user_response=user_response,
            is_audio=False
        )
        
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/gd/sessions/{session_id}/respond/audio")
async def submit_gd_audio_response(
    session_id: str,
    audio_file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    """Submit audio response in GD session"""
    
    # Validate audio file
    file_ext = os.path.splitext(audio_file.filename)[1].lower()
    if file_ext not in settings.ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid audio type. Allowed: {', '.join(settings.ALLOWED_AUDIO_EXTENSIONS)}"
        )
    
    # Save audio file
    audio_path = os.path.join(settings.UPLOAD_DIR, f"gd_audio_{session_id}_{current_user['id']}{file_ext}")
    
    try:
        with open(audio_path, "wb") as buffer:
            shutil.copyfileobj(audio_file.file, buffer)
        
        # Submit audio response
        result = await soft_skills_service.submit_gd_response(
            session_id=session_id,
            user_response="",
            is_audio=True,
            audio_file_path=audio_path
        )
        
        # Clean up
        os.remove(audio_path)
        
        return result
        
    except Exception as e:
        if os.path.exists(audio_path):
            os.remove(audio_path)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/gd/sessions/{session_id}/complete")
async def complete_gd_session(
    session_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Complete GD session and get report"""
    
    try:
        report = await soft_skills_service.complete_gd_session(session_id)
        return report
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/gd/sessions/{session_id}")
async def get_gd_session(
    session_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get GD session details"""
    
    result = supabase.table('gd_sessions').select('*').eq('id', session_id).execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="GD session not found")
    
    session = result.data[0]
    
    if session['user_id'] != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return session


# Communication Practice Routes
@router.post("/practice/communication")
async def create_communication_practice(
    practice_type: str = Form(...),
    context: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Create communication practice scenario"""
    
    try:
        scenario = await soft_skills_service.practice_communication(
            user_id=current_user['id'],
            practice_type=practice_type,
            context=context
        )
        
        return scenario
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/practice/{practice_id}/submit")
async def submit_communication_practice(
    practice_id: str,
    user_response: str = Form(...),
    current_user: dict = Depends(get_current_user)
):
    """Submit communication practice response"""
    
    try:
        evaluation = await soft_skills_service.evaluate_communication(
            practice_id=practice_id,
            user_response=user_response
        )
        
        return evaluation
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/practice/{practice_id}/submit/audio")
async def submit_communication_practice_audio(
    practice_id: str,
    audio_file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    """Submit audio communication practice"""
    
    # Validate audio file
    file_ext = os.path.splitext(audio_file.filename)[1].lower()
    if file_ext not in settings.ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid audio type"
        )
    
    audio_path = os.path.join(settings.UPLOAD_DIR, f"comm_audio_{practice_id}{file_ext}")
    
    try:
        with open(audio_path, "wb") as buffer:
            shutil.copyfileobj(audio_file.file, buffer)
        
        evaluation = await soft_skills_service.evaluate_communication(
            practice_id=practice_id,
            user_response="",
            audio_file_path=audio_path
        )
        
        os.remove(audio_path)
        
        return evaluation
        
    except Exception as e:
        if os.path.exists(audio_path):
            os.remove(audio_path)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/my-gd-sessions")
async def get_my_gd_sessions(
    current_user: dict = Depends(get_current_user)
):
    """Get all GD sessions for current user"""
    
    result = supabase.table('gd_sessions')\
        .select('*')\
        .eq('user_id', current_user['id'])\
        .order('created_at', desc=True)\
        .execute()
    
    return result.data


@router.get("/my-practice-sessions")
async def get_my_practice_sessions(
    current_user: dict = Depends(get_current_user)
):
    """Get all communication practice sessions"""
    
    result = supabase.table('communication_practice')\
        .select('*')\
        .eq('user_id', current_user['id'])\
        .order('created_at', desc=True)\
        .execute()
    
    return result.data