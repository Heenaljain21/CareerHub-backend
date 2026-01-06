"""
app/api/v1/interview.py
AI Interview Simulation API Routes
"""

from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from typing import Optional
from app.models.schemas import (
    InterviewSessionCreate,
    InterviewAnswerSubmit,
    InterviewSessionReport
)
from app.services.auth_service import get_current_user
from app.services.interview_service import interview_service
from app.core.config import settings
from app.core.database import supabase
import os
import shutil

router = APIRouter()


@router.post("/sessions")
async def create_interview_session(
    session_data: InterviewSessionCreate,
    current_user: dict = Depends(get_current_user)
):
    """Create a new AI interview session"""
    
    try:
        session = await interview_service.create_interview_session(
            user_id=current_user['id'],
            job_id=session_data.job_id,
            interview_type=session_data.interview_type,
            company_name=session_data.company_name,
            role=session_data.role,
            job_description=session_data.job_description
        )
        
        return session
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sessions/{session_id}")
async def get_interview_session(
    session_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get interview session details"""
    
    result = supabase.table('interview_sessions').select('*').eq('id', session_id).execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Interview session not found")
    
    session = result.data[0]
    
    # Check ownership
    if session['user_id'] != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return session


@router.post("/sessions/{session_id}/answers")
async def submit_interview_answer(
    session_id: str,
    answer_data: InterviewAnswerSubmit,
    current_user: dict = Depends(get_current_user)
):
    """Submit answer to interview question"""
    
    # Verify session ownership
    session = supabase.table('interview_sessions').select('user_id').eq('id', session_id).execute()
    
    if not session.data:
        raise HTTPException(status_code=404, detail="Interview session not found")
    
    if session.data[0]['user_id'] != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    try:
        evaluation = await interview_service.submit_answer(
            session_id=answer_data.session_id,
            question_id=answer_data.question_id,
            answer=answer_data.answer,
            time_taken=answer_data.time_taken
        )
        
        return evaluation
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sessions/{session_id}/answers/audio")
async def submit_audio_answer(
    session_id: str,
    question_id: str = Form(...),
    time_taken: int = Form(...),
    audio_file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    """Submit audio answer to interview question"""
    
    # Verify session ownership
    session = supabase.table('interview_sessions').select('user_id').eq('id', session_id).execute()
    
    if not session.data:
        raise HTTPException(status_code=404, detail="Interview session not found")
    
    if session.data[0]['user_id'] != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # Validate audio file
    file_ext = os.path.splitext(audio_file.filename)[1].lower()
    if file_ext not in settings.ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid audio type. Allowed: {', '.join(settings.ALLOWED_AUDIO_EXTENSIONS)}"
        )
    
    # Save audio file
    audio_path = os.path.join(settings.UPLOAD_DIR, f"audio_{session_id}_{question_id}{file_ext}")
    
    try:
        with open(audio_path, "wb") as buffer:
            shutil.copyfileobj(audio_file.file, buffer)
        
        # Transcribe audio
        answer_text = await interview_service.process_audio_answer(audio_path)
        
        # Submit answer
        evaluation = await interview_service.submit_answer(
            session_id=session_id,
            question_id=question_id,
            answer=answer_text,
            time_taken=time_taken
        )
        
        # Clean up audio file
        os.remove(audio_path)
        
        return {
            "transcription": answer_text,
            "evaluation": evaluation
        }
        
    except Exception as e:
        if os.path.exists(audio_path):
            os.remove(audio_path)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/sessions/{session_id}/complete", response_model=InterviewSessionReport)
async def complete_interview_session(
    session_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Complete interview session and generate report"""
    
    # Verify session ownership
    session = supabase.table('interview_sessions').select('user_id').eq('id', session_id).execute()
    
    if not session.data:
        raise HTTPException(status_code=404, detail="Interview session not found")
    
    if session.data[0]['user_id'] != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    try:
        report = await interview_service.complete_interview(session_id)
        return report
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/sessions/{session_id}/report", response_model=InterviewSessionReport)
async def get_interview_report(
    session_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get interview session report"""
    
    result = supabase.table('interview_sessions').select('*').eq('id', session_id).execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Interview session not found")
    
    session = result.data[0]
    
    # Check ownership
    if session['user_id'] != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    if session['status'] != 'completed':
        raise HTTPException(status_code=400, detail="Interview not completed yet")
    
    return session.get('report', {})


@router.get("/my-sessions")
async def get_my_interview_sessions(
    current_user: dict = Depends(get_current_user)
):
    """Get all interview sessions for current user"""
    
    result = supabase.table('interview_sessions')\
        .select('*')\
        .eq('user_id', current_user['id'])\
        .order('created_at', desc=True)\
        .execute()
    
    return result.data