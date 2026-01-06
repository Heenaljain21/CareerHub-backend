"""
app/api/v1/resume.py
Resume Analysis API Routes
"""

from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from typing import Optional
from app.models.schemas import ResumeAnalysisResponse
from app.services.auth_service import get_current_user
from app.services.resume_service import resume_service
from app.core.config import settings
import os
import shutil

router = APIRouter()


@router.post("/upload", response_model=ResumeAnalysisResponse)
async def upload_and_analyze_resume(
    file: UploadFile = File(...),
    linkedin_url: Optional[str] = Form(None),
    github_url: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user)
):
    """Upload and analyze resume"""
    
    # Validate file type
    file_ext = os.path.splitext(file.filename)[1].lower()
    if file_ext not in settings.ALLOWED_RESUME_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed types: {', '.join(settings.ALLOWED_RESUME_EXTENSIONS)}"
        )
    
    # Save file
    file_path = os.path.join(settings.UPLOAD_DIR, f"{current_user['id']}_{file.filename}")
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")
    
    # Extract text based on file type
    try:
        if file_ext == '.pdf':
            resume_text = resume_service.extract_text_from_pdf(file_path)
        elif file_ext in ['.docx', '.doc']:
            resume_text = resume_service.extract_text_from_docx(file_path)
        else:
            raise HTTPException(status_code=400, detail="Unsupported file format")
        
        # Analyze resume
        analysis = await resume_service.analyze_resume(
            user_id=current_user['id'],
            resume_text=resume_text,
            linkedin_url=linkedin_url,
            github_url=github_url
        )
        
        # Clean up file
        os.remove(file_path)
        
        return analysis
        
    except Exception as e:
        # Clean up file on error
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(status_code=500, detail=f"Resume analysis failed: {str(e)}")


@router.get("/analysis", response_model=ResumeAnalysisResponse)
async def get_resume_analysis(
    current_user: dict = Depends(get_current_user)
):
    """Get latest resume analysis"""
    
    analysis = await resume_service.get_user_resume_analysis(current_user['id'])
    
    if not analysis:
        raise HTTPException(
            status_code=404,
            detail="No resume analysis found. Please upload your resume first."
        )
    
    return analysis


@router.post("/analyze-text", response_model=ResumeAnalysisResponse)
async def analyze_resume_text(
    resume_text: str = Form(...),
    linkedin_url: Optional[str] = Form(None),
    github_url: Optional[str] = Form(None),
    current_user: dict = Depends(get_current_user)
):
    """Analyze resume from text input"""
    
    try:
        analysis = await resume_service.analyze_resume(
            user_id=current_user['id'],
            resume_text=resume_text,
            linkedin_url=linkedin_url,
            github_url=github_url
        )
        
        return analysis
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Resume analysis failed: {str(e)}")


@router.get("/readiness-score")
async def get_readiness_score(
    current_user: dict = Depends(get_current_user)
):
    """Get user's career readiness score"""
    
    analysis = await resume_service.get_user_resume_analysis(current_user['id'])
    
    if not analysis:
        return {
            "readiness_score": 0,
            "message": "Please upload your resume to get your readiness score"
        }
    
    return {
        "readiness_score": analysis.get('readiness_score', 0),
        "extracted_skills": analysis.get('extracted_skills', []),
        "strengths": analysis.get('strengths', []),
        "improvement_suggestions": analysis.get('improvement_suggestions', [])
    }