"""
app/api/v1/learning_path.py
Learning Path Generator API Routes
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Optional
from app.models.schemas import LearningPathRequest, LearningPathResponse
from app.services.auth_service import get_current_user
from app.services.learning_path_service import learning_path_service
from app.core.database import supabase

router = APIRouter()


@router.post("/generate", response_model=LearningPathResponse)
async def generate_learning_path(
    path_request: LearningPathRequest,
    current_user: dict = Depends(get_current_user)
):
    """Generate personalized learning path"""
    
    try:
        learning_path = await learning_path_service.generate_learning_path(
            user_id=current_user['id'],
            target_role=path_request.target_role,
            current_skills=path_request.current_skills,
            preferred_timeline=path_request.preferred_timeline
        )
        
        return learning_path
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/my-paths")
async def get_my_learning_paths(
    status: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user)
):
    """Get all learning paths for current user"""
    
    query = supabase.table('learning_paths').select('*').eq('user_id', current_user['id'])
    
    if status:
        query = query.eq('status', status)
    
    result = query.order('created_at', desc=True).execute()
    
    return result.data


@router.get("/{path_id}")
async def get_learning_path(
    path_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get learning path details"""
    
    result = supabase.table('learning_paths').select('*').eq('id', path_id).execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Learning path not found")
    
    path = result.data[0]
    
    if path['user_id'] != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    return path


@router.post("/{path_id}/progress")
async def update_learning_progress(
    path_id: str,
    resource_id: str,
    notes: Optional[str] = None,
    current_user: dict = Depends(get_current_user)
):
    """Mark a resource as completed"""
    
    # Verify path ownership
    path = supabase.table('learning_paths').select('user_id').eq('id', path_id).execute()
    
    if not path.data:
        raise HTTPException(status_code=404, detail="Learning path not found")
    
    if path.data[0]['user_id'] != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    try:
        result = await learning_path_service.update_progress(
            path_id=path_id,
            completed_resource_id=resource_id,
            notes=notes
        )
        
        return result
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{path_id}/progress")
async def get_learning_progress(
    path_id: str,
    current_user: dict = Depends(get_current_user)
):
    """Get progress for a learning path"""
    
    # Verify path ownership
    path = supabase.table('learning_paths').select('*').eq('id', path_id).execute()
    
    if not path.data:
        raise HTTPException(status_code=404, detail="Learning path not found")
    
    if path.data[0]['user_id'] != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    # Get all progress entries
    progress = supabase.table('learning_progress').select('*').eq('path_id', path_id).execute()
    
    return {
        "path_id": path_id,
        "overall_progress": path.data[0].get('progress', 0),
        "completed_items": progress.data,
        "total_completed": len(progress.data)
    }


@router.get("/recommendations/{category}")
async def get_resource_recommendations(
    category: str,
    current_user: dict = Depends(get_current_user)
):
    """Get personalized resource recommendations"""
    
    try:
        recommendations = await learning_path_service.get_recommendations(
            user_id=current_user['id'],
            category=category
        )
        
        return recommendations
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/projects/suggestions")
async def get_project_suggestions(
    skill_focus: Optional[str] = Query(None),
    current_user: dict = Depends(get_current_user)
):
    """Get portfolio project suggestions"""
    
    try:
        projects = await learning_path_service.suggest_projects(
            user_id=current_user['id'],
            skill_focus=skill_focus
        )
        
        return projects
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{path_id}/status")
async def update_path_status(
    path_id: str,
    status: str,
    current_user: dict = Depends(get_current_user)
):
    """Update learning path status (active, paused, completed)"""
    
    # Verify path ownership
    path = supabase.table('learning_paths').select('user_id').eq('id', path_id).execute()
    
    if not path.data:
        raise HTTPException(status_code=404, detail="Learning path not found")
    
    if path.data[0]['user_id'] != current_user['id']:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    result = supabase.table('learning_paths').update({
        'status': status
    }).eq('id', path_id).execute()
    
    return result.data[0]