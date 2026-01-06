"""
app/api/v1/applications.py
Job Applications API Routes
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List
from app.models.schemas import ApplicationCreate, ApplicationResponse, ApplicationStatus
from app.services.auth_service import get_current_user, require_role
from app.core.database import supabase
from datetime import datetime
import uuid

router = APIRouter()


@router.post("/", response_model=ApplicationResponse, status_code=201)
async def apply_for_job(
    application_data: ApplicationCreate,
    current_user: dict = Depends(get_current_user)
):
    """Apply for a job"""
    
    # Check if user has resume analysis
    resume_check = supabase.table('resume_analyses').select('id').eq('user_id', current_user['id']).execute()
    
    if not resume_check.data:
        raise HTTPException(
            status_code=400,
            detail="Please complete resume analysis before applying"
        )
    
    # Check if already applied
    existing = supabase.table('applications')\
        .select('*')\
        .eq('user_id', current_user['id'])\
        .eq('job_id', application_data.job_id)\
        .execute()
    
    if existing.data:
        raise HTTPException(status_code=400, detail="You have already applied for this job")
    
    # Create application
    app_dict = {
        "id": str(uuid.uuid4()),
        "user_id": current_user['id'],
        "job_id": application_data.job_id,
        "cover_letter": application_data.cover_letter,
        "status": ApplicationStatus.PENDING,
        "applied_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat()
    }
    
    result = supabase.table('applications').insert(app_dict).execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to submit application")
    
    return result.data[0]


@router.get("/my-applications", response_model=List[ApplicationResponse])
async def get_my_applications(
    status: str = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: dict = Depends(get_current_user)
):
    """Get user's applications"""
    query = supabase.table('applications').select('*, jobs(*)').eq('user_id', current_user['id'])
    
    if status:
        query = query.eq('status', status)
    
    result = query.order('applied_at', desc=True).range(skip, skip + limit - 1).execute()
    
    # Restructure data
    applications = []
    for app in result.data:
        app_data = {**app}
        if 'jobs' in app_data:
            app_data['job'] = app_data.pop('jobs')
        applications.append(app_data)
    
    return applications


@router.get("/{application_id}", response_model=ApplicationResponse)
async def get_application(
    application_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get application details"""
    result = supabase.table('applications').select('*, jobs(*)').eq('id', application_id).execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Application not found")
    
    app_data = result.data[0]
    
    # Check ownership or recruiter access
    if app_data['user_id'] != current_user['id']:
        # Check if current user is the recruiter for this job
        job = supabase.table('jobs').select('company_id').eq('id', app_data['job_id']).execute()
        if not job.data or job.data[0]['company_id'] != current_user['id']:
            if current_user['role'] != 'admin':
                raise HTTPException(status_code=403, detail="Not authorized")
    
    if 'jobs' in app_data:
        app_data['job'] = app_data.pop('jobs')
    
    return app_data


@router.put("/{application_id}/status")
async def update_application_status(
    application_id: str,
    status: ApplicationStatus,
    current_user: dict = Depends(require_role(["recruiter", "admin"]))
):
    """Update application status (Recruiters only)"""
    
    # Get application
    app = supabase.table('applications').select('*, jobs(company_id)').eq('id', application_id).execute()
    
    if not app.data:
        raise HTTPException(status_code=404, detail="Application not found")
    
    app_data = app.data[0]
    
    # Check if recruiter owns the job
    if current_user['role'] != 'admin':
        if app_data['jobs']['company_id'] != current_user['id']:
            raise HTTPException(status_code=403, detail="Not authorized")
    
    # Update status
    result = supabase.table('applications').update({
        "status": status,
        "updated_at": datetime.utcnow().isoformat()
    }).eq('id', application_id).execute()
    
    return result.data[0]


@router.delete("/{application_id}")
async def withdraw_application(
    application_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Withdraw job application"""
    
    # Check ownership
    app = supabase.table('applications').select('user_id').eq('id', application_id).execute()
    
    if not app.data:
        raise HTTPException(status_code=404, detail="Application not found")
    
    if app.data[0]['user_id'] != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    supabase.table('applications').delete().eq('id', application_id).execute()
    
    return {"message": "Application withdrawn successfully"}


@router.get("/job/{job_id}/applicants", response_model=List[ApplicationResponse])
async def get_job_applicants(
    job_id: str,
    status: str = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: dict = Depends(require_role(["recruiter", "admin"]))
):
    """Get all applicants for a job (Recruiters only)"""
    
    # Check job ownership
    job = supabase.table('jobs').select('company_id').eq('id', job_id).execute()
    
    if not job.data:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if current_user['role'] != 'admin':
        if job.data[0]['company_id'] != current_user['id']:
            raise HTTPException(status_code=403, detail="Not authorized")
    
    query = supabase.table('applications').select('*').eq('job_id', job_id)
    
    if status:
        query = query.eq('status', status)
    
    result = query.order('applied_at', desc=True).range(skip, skip + limit - 1).execute()
    
    return result.data