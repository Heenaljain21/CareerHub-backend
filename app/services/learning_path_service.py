"""
app/services/learning_path_service.py
Personalized Learning Path Generator
"""

import json
import uuid
from typing import Dict, List, Any
from datetime import datetime, timedelta

from app.services.groq_service import groq_service
from app.core.database import supabase


class LearningPathService:
    
    @staticmethod
    async def generate_learning_path(
        user_id: str,
        target_role: str,
        current_skills: List[str],
        preferred_timeline: str = "3 months"
    ) -> Dict[str, Any]:
        """
        Generate personalized learning path
        """
        
        # Get user's resume analysis for context
        resume_analysis = supabase.table('resume_analyses')\
            .select('*')\
            .eq('user_id', user_id)\
            .order('created_at', desc=True)\
            .limit(1)\
            .execute()
        
        user_context = ""
        if resume_analysis.data:
            analysis = resume_analysis.data[0]
            user_context = f"""
Current Experience: {analysis.get('experience_years', 0)} years
Existing Skills: {', '.join(analysis.get('extracted_skills', []))}
Strengths: {', '.join(analysis.get('strengths', []))}
Recent Projects: {len(analysis.get('projects', []))}
"""
        
        prompt = f"""Create a comprehensive learning path:

TARGET ROLE: {target_role}
TIMELINE: {preferred_timeline}
CURRENT SKILLS: {', '.join(current_skills)}

USER CONTEXT:
{user_context}

Generate a detailed, actionable learning path including:
1. Skill gap analysis
2. Learning phases (beginner, intermediate, advanced)
3. Specific courses, tutorials, and resources (with platforms and URLs when possible)
4. Project ideas to build portfolio
5. Certifications to pursue
6. Practice resources
7. Timeline and milestones
8. Estimated hours per week

Focus on free and affordable resources. Include mix of:
- Online courses (Coursera, Udemy, freeCodeCamp, etc.)
- Documentation and tutorials
- Open source projects to contribute to
- Books and reading materials
- Practice platforms
- Community resources

Make it realistic and achievable within the given timeline."""

        schema = """{
  "path_id": "unique_id",
  "target_role": "Target Job Role",
  "current_level": "beginner/intermediate/advanced",
  "target_level": "intermediate/advanced/expert",
  "estimated_duration": "3 months",
  "hours_per_week": 15,
  "skill_gaps": [
    {
      "skill": "Skill name",
      "current_level": "none/basic/intermediate",
      "target_level": "intermediate/advanced/expert",
      "priority": "high/medium/low"
    }
  ],
  "phases": [
    {
      "phase_number": 1,
      "title": "Phase title",
      "duration": "4 weeks",
      "objectives": ["objective1", "objective2"],
      "resources": [
        {
          "title": "Resource title",
          "type": "course/tutorial/book/project/certification",
          "platform": "Platform name",
          "url": "https://example.com",
          "duration": "10 hours",
          "difficulty": "beginner/intermediate/advanced",
          "is_free": true,
          "priority": "high/medium/low"
        }
      ],
      "projects": [
        {
          "title": "Project title",
          "description": "What to build",
          "skills_practiced": ["skill1", "skill2"],
          "estimated_time": "20 hours"
        }
      ]
    }
  ],
  "certifications": [
    {
      "name": "Certification name",
      "provider": "Provider",
      "cost": "$0 or amount",
      "importance": "high/medium/low",
      "when_to_take": "After phase X"
    }
  ],
  "milestones": [
    {
      "week": 4,
      "title": "Milestone title",
      "deliverables": ["deliverable1", "deliverable2"],
      "skills_achieved": ["skill1", "skill2"]
    }
  ],
  "practice_resources": [
    {
      "type": "coding_practice/interview_prep/projects",
      "platform": "Platform name",
      "url": "https://example.com",
      "description": "What it offers"
    }
  ],
  "community_resources": [
    {
      "type": "forum/discord/meetup",
      "name": "Resource name",
      "url": "https://example.com",
      "description": "Why join"
    }
  ],
  "success_metrics": [
    "metric1",
    "metric2"
  ],
  "tips": [
    "tip1",
    "tip2"
  ]
}"""
        
        try:
            result = await groq_service.generate_structured_response(prompt, schema)
            
            # Save learning path
            path_id = str(uuid.uuid4())
            result['path_id'] = path_id
            
            path_data = {
                "id": path_id,
                "user_id": user_id,
                "target_role": target_role,
                "current_skills": current_skills,
                "timeline": preferred_timeline,
                "path_data": result,
                "progress": 0,
                "status": "active",
                "created_at": datetime.utcnow().isoformat()
            }
            
            supabase.table('learning_paths').insert(path_data).execute()
            
            return result
            
        except Exception as e:
            raise Exception(f"Failed to generate learning path: {str(e)}")
    
    @staticmethod
    async def update_progress(
        path_id: str,
        completed_resource_id: str,
        notes: str = None
    ) -> Dict[str, Any]:
        """
        Update learning path progress
        """
        
        # Get learning path
        path = supabase.table('learning_paths').select('*').eq('id', path_id).execute()
        
        if not path.data:
            raise Exception("Learning path not found")
        
        # Record progress
        progress_data = {
            "id": str(uuid.uuid4()),
            "path_id": path_id,
            "resource_id": completed_resource_id,
            "notes": notes,
            "completed_at": datetime.utcnow().isoformat()
        }
        
        supabase.table('learning_progress').insert(progress_data).execute()
        
        # Calculate new progress percentage
        all_progress = supabase.table('learning_progress').select('*').eq('path_id', path_id).execute()
        
        path_data = path.data[0]['path_data']
        total_resources = sum([
            len(phase.get('resources', []))
            for phase in path_data.get('phases', [])
        ])
        
        completed_count = len(all_progress.data)
        progress_percentage = (completed_count / total_resources * 100) if total_resources > 0 else 0
        
        # Update path
        supabase.table('learning_paths').update({
            "progress": progress_percentage,
            "updated_at": datetime.utcnow().isoformat()
        }).eq('id', path_id).execute()
        
        return {
            "progress": progress_percentage,
            "completed_resources": completed_count,
            "total_resources": total_resources,
            "message": "Progress updated successfully"
        }
    
    @staticmethod
    async def get_recommendations(
        user_id: str,
        category: str = "all"  # courses, projects, certifications, all
    ) -> List[Dict[str, Any]]:
        """
        Get personalized resource recommendations
        """
        
        # Get user profile and learning paths
        user = supabase.table('users').select('*').eq('id', user_id).execute()
        paths = supabase.table('learning_paths').select('*').eq('user_id', user_id).eq('status', 'active').execute()
        
        if not user.data:
            raise Exception("User not found")
        
        user_data = user.data[0]
        user_skills = user_data.get('skills', [])
        
        prompt = f"""Recommend learning resources:

USER SKILLS: {', '.join(user_skills)}
READINESS SCORE: {user_data.get('readiness_score', 0)}
CATEGORY: {category}

Recommend 10 high-quality resources that would help this user grow.
Focus on trending technologies and in-demand skills.

For each recommendation provide:
1. Resource title
2. Type (course/project/certification/tutorial)
3. Platform
4. URL (if available)
5. Why it's recommended
6. Difficulty level
7. Estimated time
8. Cost (prefer free/affordable)"""

        schema = """{
  "recommendations": [
    {
      "title": "Resource title",
      "type": "course/project/certification/tutorial",
      "platform": "Platform name",
      "url": "https://example.com",
      "description": "Brief description",
      "why_recommended": "Why it's good for this user",
      "difficulty": "beginner/intermediate/advanced",
      "duration": "10 hours",
      "cost": "$0 or amount",
      "rating": 4.5,
      "skills_covered": ["skill1", "skill2"]
    }
  ]
}"""
        
        result = await groq_service.generate_structured_response(prompt, schema)
        return result.get('recommendations', [])
    
    @staticmethod
    async def suggest_projects(
        user_id: str,
        skill_focus: str = None
    ) -> List[Dict[str, Any]]:
        """
        Suggest portfolio projects
        """
        
        user = supabase.table('users').select('*').eq('id', user_id).execute()
        
        if not user.data:
            raise Exception("User not found")
        
        user_data = user.data[0]
        user_skills = user_data.get('skills', [])
        
        prompt = f"""Suggest portfolio projects:

USER SKILLS: {', '.join(user_skills)}
FOCUS AREA: {skill_focus or 'General skill development'}

Suggest 8-10 project ideas that:
1. Showcase user's skills
2. Are impressive to recruiters
3. Solve real problems
4. Can be completed in reasonable time
5. Demonstrate different aspects of skill

For each project provide:
- Title and description
- Technologies/skills used
- Difficulty level
- Estimated time
- Key features to implement
- How it helps career
- Similar projects for inspiration"""

        schema = """{
  "projects": [
    {
      "title": "Project title",
      "description": "What to build",
      "category": "web/mobile/ml/data/other",
      "skills_required": ["skill1", "skill2"],
      "difficulty": "beginner/intermediate/advanced",
      "estimated_time": "40 hours",
      "key_features": ["feature1", "feature2"],
      "career_impact": "How this helps career",
      "inspiration_links": ["url1", "url2"],
      "deployment_suggestions": "Where to deploy"
    }
  ]
}"""
        
        result = await groq_service.generate_structured_response(prompt, schema)
        return result.get('projects', [])


learning_path_service = LearningPathService()