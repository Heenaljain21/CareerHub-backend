"""
app/api/v1/jobs.py
Jobs and Internships API Routes
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Optional
from app.models.schemas import JobCreate, JobResponse, JobFilter
from app.services.auth_service import get_current_user, require_role
from app.core.database import supabase
from datetime import datetime
import uuid

router = APIRouter()


@router.post("/", response_model=JobResponse, status_code=201)
async def create_job(
    job_data: JobCreate,
    current_user: dict = Depends(require_role(["recruiter", "admin"]))
):
    """Create a new job posting (Recruiters only)"""
    job_dict = job_data.dict()
    job_dict['id'] = str(uuid.uuid4())
    job_dict['company_id'] = current_user['id']
    job_dict['created_at'] = datetime.utcnow().isoformat()
    job_dict['is_active'] = True
    
    result = supabase.table('jobs').insert(job_dict).execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to create job")
    
    return result.data[0]


@router.get("/", response_model=List[JobResponse])
async def list_jobs(
    job_type: Optional[str] = None,
    location: Optional[str] = None,
    search: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100)
):
    """List all active jobs with filters"""
    query = supabase.table('jobs').select('*').eq('is_active', True)
    
    if job_type:
        query = query.eq('job_type', job_type)
    
    if location:
        query = query.ilike('location', f'%{location}%')
    
    if search:
        query = query.or_(f'title.ilike.%{search}%,company.ilike.%{search}%,description.ilike.%{search}%')
    
    result = query.order('created_at', desc=True).range(skip, skip + limit - 1).execute()
    
    return result.data


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(job_id: str):
    """Get job details"""
    result = supabase.table('jobs').select('*').eq('id', job_id).execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return result.data[0]


@router.put("/{job_id}", response_model=JobResponse)
async def update_job(
    job_id: str,
    job_data: JobCreate,
    current_user: dict = Depends(require_role(["recruiter", "admin"]))
):
    """Update job posting"""
    # Check ownership
    job = supabase.table('jobs').select('*').eq('id', job_id).execute()
    
    if not job.data:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.data[0]['company_id'] != current_user['id'] and current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Not authorized to update this job")
    
    update_dict = job_data.dict()
    result = supabase.table('jobs').update(update_dict).eq('id', job_id).execute()
    
    return result.data[0]


@router.delete("/{job_id}")
async def delete_job(
    job_id: str,
    current_user: dict = Depends(require_role(["recruiter", "admin"]))
):
    """Delete job posting"""
    # Check ownership
    job = supabase.table('jobs').select('*').eq('id', job_id).execute()
    
    if not job.data:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.data[0]['company_id'] != current_user['id'] and current_user['role'] != 'admin':
        raise HTTPException(status_code=403, detail="Not authorized to delete this job")
    
    supabase.table('jobs').delete().eq('id', job_id).execute()
    
    return {"message": "Job deleted successfully"}


@router.get("/{job_id}/match-score")
async def get_job_match_score(
    job_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get match score between user profile and job"""
    from app.services.resume_service import resume_service
    
    # Get job
    job = supabase.table('jobs').select('*').eq('id', job_id).execute()
    if not job.data:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job_data = job.data[0]
    
    # Get user's resume analysis
    resume_analysis = await resume_service.get_user_resume_analysis(current_user['id'])
    
    if not resume_analysis:
        raise HTTPException(
            status_code=400,
            detail="Please upload and analyze your resume first"
        )
    
    # Calculate match score
    match_result = await resume_service.get_job_match_score(
        resume_analysis=resume_analysis,
        job_requirements=job_data.get('requirements', []),
        job_skills=job_data.get('skills_required', [])
    )
    
    return match_result