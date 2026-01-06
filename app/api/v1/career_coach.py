"""
app/api/v1/career_coach.py
AI Career Coach API Routes
"""

from fastapi import APIRouter, HTTPException, Depends
from app.models.schemas import CareerQuestion, CareerAdvice
from app.services.auth_service import get_current_user
from app.services.groq_service import groq_service
from app.core.database import supabase
from datetime import datetime
import uuid

router = APIRouter()


@router.post("/ask", response_model=CareerAdvice)
async def ask_career_coach(
    question_data: CareerQuestion,
    current_user: dict = Depends(get_current_user)
):
    """Ask AI Career Coach a question"""
    
    # Get user context
    user_data = await supabase.table('users').select('*').eq('id', current_user['id']).execute()
    resume_analysis = await supabase.table('resume_analyses')\
        .select('*')\
        .eq('user_id', current_user['id'])\
        .order('created_at', desc=True)\
        .limit(1)\
        .execute()
    
    user_context = ""
    if user_data.data:
        user = user_data.data[0]
        user_context += f"Skills: {', '.join(user.get('skills', []))}\n"
        user_context += f"Readiness Score: {user.get('readiness_score', 0)}\n"
    
    if resume_analysis.data:
        analysis = resume_analysis.data[0]
        user_context += f"Experience: {analysis.get('experience_years', 0)} years\n"
        user_context += f"Strengths: {', '.join(analysis.get('strengths', []))}\n"
    
    system_prompt = f"""You are an expert AI Career Coach helping students and professionals with their career development. 

USER PROFILE:
{user_context}

Provide practical, actionable advice that:
1. Is specific and tailored to their profile
2. Includes concrete action items
3. Suggests relevant resources
4. Is encouraging but realistic
5. Focuses on skill development and career growth

Be supportive, professional, and insightful."""

    prompt = f"""QUESTION: {question_data.question}

{f'CONTEXT: {question_data.context}' if question_data.context else ''}

Provide comprehensive career advice including:
1. Direct answer to the question
2. 3-5 specific action items
3. Relevant resources or tools
4. Timeline or next steps"""

    schema = """{
  "advice": "Comprehensive advice text",
  "action_items": ["action1", "action2", "action3"],
  "resources": ["resource1", "resource2"],
  "timeline": "Suggested timeline",
  "additional_tips": ["tip1", "tip2"]
}"""
    
    try:
        result = await groq_service.generate_structured_response(prompt, schema)
        
        # Save interaction
        interaction_id = str(uuid.uuid4())
        interaction_data = {
            "id": interaction_id,
            "user_id": current_user['id'],
            "question": question_data.question,
            "context": question_data.context,
            "advice": result.get('advice', ''),
            "action_items": result.get('action_items', []),
            "resources": result.get('resources', []),
            "created_at": datetime.utcnow().isoformat()
        }
        
        supabase.table('career_coach_interactions').insert(interaction_data).execute()
        
        return CareerAdvice(
            question=question_data.question,
            advice=result.get('advice', ''),
            action_items=result.get('action_items', []),
            resources=result.get('resources', []),
            timestamp=datetime.utcnow()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/history")
async def get_career_coach_history(
    limit: int = 20,
    current_user: dict = Depends(get_current_user)
):
    """Get career coach conversation history"""
    
    result = supabase.table('career_coach_interactions')\
        .select('*')\
        .eq('user_id', current_user['id'])\
        .order('created_at', desc=True)\
        .limit(limit)\
        .execute()
    
    return result.data


@router.post("/resume-tips")
async def get_resume_improvement_tips(
    current_user: dict = Depends(get_current_user)
):
    """Get personalized resume improvement tips"""
    
    # Get latest resume analysis
    resume_analysis = await supabase.table('resume_analyses')\
        .select('*')\
        .eq('user_id', current_user['id'])\
        .order('created_at', desc=True)\
        .limit(1)\
        .execute()
    
    if not resume_analysis.data:
        raise HTTPException(
            status_code=400,
            detail="Please upload your resume first"
        )
    
    analysis = resume_analysis.data[0]
    
    prompt = f"""Provide resume improvement tips based on this analysis:

CURRENT RESUME ANALYSIS:
- Readiness Score: {analysis.get('readiness_score', 0)}
- Skills: {', '.join(analysis.get('extracted_skills', []))}
- Strengths: {', '.join(analysis.get('strengths', []))}
- Weaknesses: {', '.join(analysis.get('weaknesses', []))}
- Experience: {analysis.get('experience_years', 0)} years

Provide:
1. Top 5 specific improvements to make
2. What to add to make it more impressive
3. What to remove or rewrite
4. Formatting suggestions
5. Keywords to include for ATS
6. Industry-specific tips"""

    schema = """{
  "top_improvements": ["improvement1", "improvement2"],
  "additions": ["what to add 1", "what to add 2"],
  "removals": ["what to remove 1", "what to remove 2"],
  "formatting_tips": ["tip1", "tip2"],
  "ats_keywords": ["keyword1", "keyword2"],
  "industry_tips": ["tip1", "tip2"],
  "overall_advice": "Comprehensive advice"
}"""
    
    result = await groq_service.generate_structured_response(prompt, schema)
    return result


@router.post("/interview-prep")
async def get_interview_prep_advice(
    job_role: str,
    company: str = None,
    current_user: dict = Depends(get_current_user)
):
    """Get personalized interview preparation advice"""
    
    # Get user context
    resume_analysis = await supabase.table('resume_analyses')\
        .select('*')\
        .eq('user_id', current_user['id'])\
        .order('created_at', desc=True)\
        .limit(1)\
        .execute()
    
    user_skills = []
    if resume_analysis.data:
        user_skills = resume_analysis.data[0].get('extracted_skills', [])
    
    prompt = f"""Provide interview preparation advice:

TARGET ROLE: {job_role}
{f'COMPANY: {company}' if company else ''}
YOUR SKILLS: {', '.join(user_skills)}

Provide comprehensive interview prep including:
1. Common questions to expect
2. How to answer based on your profile
3. Questions you should ask
4. Topics to brush up on
5. Company research tips
6. Day-before checklist
7. Body language tips"""

    schema = """{
  "common_questions": ["question1", "question2"],
  "answer_strategies": ["strategy1", "strategy2"],
  "questions_to_ask": ["question1", "question2"],
  "topics_to_review": ["topic1", "topic2"],
  "research_tips": ["tip1", "tip2"],
  "day_before_checklist": ["item1", "item2"],
  "body_language_tips": ["tip1", "tip2"],
  "confidence_advice": "How to stay confident"
}"""
    
    result = await groq_service.generate_structured_response(prompt, schema)
    return result


@router.post("/career-path")
async def get_career_path_suggestions(
    current_role: str = None,
    target_role: str = None,
    current_user: dict = Depends(get_current_user)
):
    """Get career path and progression suggestions"""
    
    # Get user context
    user_data = await supabase.table('users').select('*').eq('id', current_user['id']).execute()
    resume_analysis = await supabase.table('resume_analyses')\
        .select('*')\
        .eq('user_id', current_user['id'])\
        .order('created_at', desc=True)\
        .limit(1)\
        .execute()
    
    user_skills = []
    experience = 0
    
    if resume_analysis.data:
        user_skills = resume_analysis.data[0].get('extracted_skills', [])
        experience = resume_analysis.data[0].get('experience_years', 0)
    
    prompt = f"""Suggest career paths and progression:

CURRENT SITUATION:
- Current Role: {current_role or 'Not specified'}
- Target Role: {target_role or 'Open to suggestions'}
- Skills: {', '.join(user_skills)}
- Experience: {experience} years

Provide:
1. Suggested career paths (3-5 options)
2. Required skills for each path
3. Timeline for progression
4. Salary expectations
5. Growth potential
6. How to transition
7. Certifications needed"""

    schema = """{
  "career_paths": [
    {
      "role": "Role title",
      "description": "What this role involves",
      "required_skills": ["skill1", "skill2"],
      "timeline": "2-3 years",
      "salary_range": "$XX,XXX - $XX,XXX",
      "growth_potential": "High/Medium/Low",
      "transition_steps": ["step1", "step2"]
    }
  ],
  "recommended_certifications": ["cert1", "cert2"],
  "networking_advice": "How to network for this path",
  "overall_strategy": "Comprehensive strategy"
}"""
    
    result = await groq_service.generate_structured_response(prompt, schema)
    return result