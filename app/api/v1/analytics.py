"""
app/api/v1/analytics.py
Analytics and Dashboard API Routes
"""

from fastapi import APIRouter, HTTPException, Depends
from app.models.schemas import CareerDashboard, ProgressStats, SkillGap
from app.services.auth_service import get_current_user
from app.core.database import supabase
from datetime import datetime, timedelta
from typing import List, Dict

router = APIRouter()


@router.get("/dashboard", response_model=CareerDashboard)
async def get_career_dashboard(
    current_user: dict = Depends(get_current_user)
):
    """Get comprehensive career dashboard"""
    
    user_id = current_user['id']
    
    # Get user data
    user = await supabase.table('users').select('*').eq('id', user_id).execute()
    user_data = user.data[0] if user.data else {}
    
    # Get resume analysis
    resume = await supabase.table('resume_analyses')\
        .select('*')\
        .eq('user_id', user_id)\
        .order('created_at', desc=True)\
        .limit(1)\
        .execute()
    
    # Get interview statistics
    interviews = await supabase.table('interview_sessions')\
        .select('*')\
        .eq('user_id', user_id)\
        .execute()
    
    completed_interviews = [i for i in interviews.data if i.get('status') == 'completed']
    avg_interview_score = sum([i.get('overall_score', 0) for i in completed_interviews]) / len(completed_interviews) if completed_interviews else 0
    
    # Get application statistics
    applications = await supabase.table('applications')\
        .select('*')\
        .eq('user_id', user_id)\
        .execute()
    
    # Get learning path progress
    learning_paths = await supabase.table('learning_paths')\
        .select('*')\
        .eq('user_id', user_id)\
        .execute()
    
    total_learning_hours = sum([
        len(path.get('path_data', {}).get('phases', [])) * 10  # Rough estimate
        for path in learning_paths.data
    ])
    
    # Calculate progress stats
    progress_stats = ProgressStats(
        readiness_score=user_data.get('readiness_score', 0),
        interviews_completed=len(completed_interviews),
        applications_sent=len(applications.data),
        skills_acquired=len(user_data.get('skills', [])),
        learning_hours=total_learning_hours,
        improvement_rate=avg_interview_score
    )
    
    # Calculate skill gaps
    skill_gaps = []
    if resume.data:
        analysis = resume.data[0]
        current_skills = set([s.lower() for s in analysis.get('extracted_skills', [])])
        recommended_roles = analysis.get('recommended_roles', [])
        
        # Get required skills for recommended roles (simplified)
        for role in recommended_roles[:3]:
            skill_gaps.append(SkillGap(
                skill=role,
                current_level=analysis.get('readiness_score', 0) / 100,
                target_level=0.9,
                gap=0.9 - (analysis.get('readiness_score', 0) / 100),
                priority="high"
            ))
    
    # Get recent interviews
    recent_interviews = sorted(
        interviews.data,
        key=lambda x: x.get('created_at', ''),
        reverse=True
    )[:5]
    
    # Get recommended jobs
    jobs = await supabase.table('jobs')\
        .select('*')\
        .eq('is_active', True)\
        .limit(10)\
        .execute()
    
    recommended_jobs = []
    user_skills = set([s.lower() for s in user_data.get('skills', [])])
    
    for job in jobs.data:
        job_skills = set([s.lower() for s in job.get('skills_required', [])])
        match = len(user_skills.intersection(job_skills))
        if match > 0:
            recommended_jobs.append(job)
    
    recommended_jobs = sorted(recommended_jobs, key=lambda x: len(set([s.lower() for s in x.get('skills_required', [])]).intersection(user_skills)), reverse=True)[:5]
    
    # Learning progress
    learning_progress = {
        "active_paths": len([p for p in learning_paths.data if p.get('status') == 'active']),
        "completed_paths": len([p for p in learning_paths.data if p.get('status') == 'completed']),
        "total_progress": sum([p.get('progress', 0) for p in learning_paths.data]) / len(learning_paths.data) if learning_paths.data else 0
    }
    
    # Next steps
    next_steps = _generate_next_steps(
        readiness_score=progress_stats.readiness_score,
        interviews_completed=progress_stats.interviews_completed,
        applications_sent=progress_stats.applications_sent,
        has_resume=bool(resume.data)
    )
    
    return CareerDashboard(
        user_id=user_id,
        progress_stats=progress_stats,
        skill_gaps=skill_gaps,
        recent_interviews=[
            {
                "id": i['id'],
                "company": i.get('company_name', ''),
                "role": i.get('role', ''),
                "score": i.get('overall_score', 0),
                "date": i.get('created_at', '')
            }
            for i in recent_interviews
        ],
        recommended_jobs=recommended_jobs,
        learning_progress=learning_progress,
        next_steps=next_steps
    )


def _generate_next_steps(
    readiness_score: float,
    interviews_completed: int,
    applications_sent: int,
    has_resume: bool
) -> List[str]:
    """Generate personalized next steps"""
    steps = []
    
    if not has_resume:
        steps.append("Upload and analyze your resume to get personalized insights")
    
    if readiness_score < 50:
        steps.append("Focus on building skills - check your learning path recommendations")
    
    if interviews_completed < 3:
        steps.append("Practice with AI interviews to build confidence")
    
    if applications_sent < 5:
        steps.append("Start applying to jobs that match your profile")
    
    if readiness_score < 70:
        steps.append("Complete soft skills training to improve communication")
    
    steps.append("Update your LinkedIn and GitHub profiles")
    steps.append("Build a portfolio project to showcase your skills")
    
    return steps[:5]


@router.get("/progress/chart")
async def get_progress_chart(
    period: str = "30d",  # 7d, 30d, 90d
    current_user: dict = Depends(get_current_user)
):
    """Get progress chart data over time"""
    
    user_id = current_user['id']
    
    # Calculate date range
    days = int(period.replace('d', ''))
    start_date = datetime.utcnow() - timedelta(days=days)
    
    # Get all resume analyses
    analyses = await supabase.table('resume_analyses')\
        .select('readiness_score, created_at')\
        .eq('user_id', user_id)\
        .gte('created_at', start_date.isoformat())\
        .order('created_at')\
        .execute()
    
    # Get interview scores over time
    interviews = await supabase.table('interview_sessions')\
        .select('overall_score, completed_at')\
        .eq('user_id', user_id)\
        .eq('status', 'completed')\
        .gte('completed_at', start_date.isoformat())\
        .order('completed_at')\
        .execute()
    
    return {
        "readiness_scores": [
            {
                "date": a['created_at'],
                "score": a.get('readiness_score', 0)
            }
            for a in analyses.data
        ],
        "interview_scores": [
            {
                "date": i['completed_at'],
                "score": i.get('overall_score', 0)
            }
            for i in interviews.data
        ]
    }


@router.get("/stats/summary")
async def get_stats_summary(
    current_user: dict = Depends(get_current_user)
):
    """Get summary statistics"""
    
    user_id = current_user['id']
    
    # Count various activities
    interviews_count = await supabase.table('interview_sessions')\
        .select('id', count='exact')\
        .eq('user_id', user_id)\
        .execute()
    
    applications_count = await supabase.table('applications')\
        .select('id', count='exact')\
        .eq('user_id', user_id)\
        .execute()
    
    gd_sessions_count = await supabase.table('gd_sessions')\
        .select('id', count='exact')\
        .eq('user_id', user_id)\
        .execute()
    
    learning_paths_count = await supabase.table('learning_paths')\
        .select('id', count='exact')\
        .eq('user_id', user_id)\
        .execute()
    
    return {
        "total_interviews": interviews_count.count or 0,
        "total_applications": applications_count.count or 0,
        "total_gd_sessions": gd_sessions_count.count or 0,
        "total_learning_paths": learning_paths_count.count or 0
    }


@router.get("/skills/analysis")
async def get_skills_analysis(
    current_user: dict = Depends(get_current_user)
):
    """Get detailed skills analysis"""
    
    user_id = current_user['id']
    
    # Get latest resume analysis
    resume = await supabase.table('resume_analyses')\
        .select('*')\
        .eq('user_id', user_id)\
        .order('created_at', desc=True)\
        .limit(1)\
        .execute()
    
    if not resume.data:
        raise HTTPException(
            status_code=404,
            detail="No resume analysis found"
        )
    
    analysis = resume.data[0]
    
    # Get market demand for skills (simplified - in production, use real job market data)
    skills = analysis.get('extracted_skills', [])
    
    skills_analysis = [
        {
            "skill": skill,
            "proficiency": "intermediate",  # Could be enhanced with more detailed analysis
            "market_demand": "high",  # Could be enhanced with job market API
            "jobs_available": 100,  # Mock data
            "avg_salary": "$80,000"  # Mock data
        }
        for skill in skills
    ]
    
    return {
        "total_skills": len(skills),
        "skills_breakdown": skills_analysis,
        "strengths": analysis.get('strengths', []),
        "areas_for_improvement": analysis.get('weaknesses', []),
        "recommended_skills": analysis.get('improvement_suggestions', [])
    }


@router.get("/comparison/peers")
async def get_peer_comparison(
    current_user: dict = Depends(get_current_user)
):
    """Compare with peer averages (anonymized)"""
    
    user_id = current_user['id']
    
    # Get user stats
    user = await supabase.table('users').select('readiness_score').eq('id', user_id).execute()
    user_score = user.data[0].get('readiness_score', 0) if user.data else 0
    
    # Get peer averages (anonymized)
    all_users = await supabase.table('users')\
        .select('readiness_score')\
        .not_('readiness_score', 'is', None)\
        .execute()
    
    if all_users.data:
        scores = [u.get('readiness_score', 0) for u in all_users.data]
        peer_avg = sum(scores) / len(scores)
    else:
        peer_avg = 0
    
    return {
        "your_score": user_score,
        "peer_average": peer_avg,
        "percentile": _calculate_percentile(user_score, [u.get('readiness_score', 0) for u in all_users.data]),
        "comparison": "above_average" if user_score > peer_avg else "below_average"
    }


def _calculate_percentile(score: float, all_scores: List[float]) -> float:
    """Calculate percentile rank"""
    if not all_scores:
        return 0
    
    below = len([s for s in all_scores if s < score])
    return (below / len(all_scores)) * 100