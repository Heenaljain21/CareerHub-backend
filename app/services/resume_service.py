"""
app/services/resume_service.py
Resume Analysis and Parsing Service
"""

import PyPDF2
import docx
import re
import json
from typing import Dict, List, Any
from datetime import datetime
import uuid

from app.services.groq_service import groq_service
from app.core.database import supabase


class ResumeService:
    
    @staticmethod
    def extract_text_from_pdf(file_path: str) -> str:
        """Extract text from PDF file"""
        text = ""
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
        except Exception as e:
            raise Exception(f"Error extracting PDF: {str(e)}")
        return text
    
    @staticmethod
    def extract_text_from_docx(file_path: str) -> str:
        """Extract text from DOCX file"""
        text = ""
        try:
            doc = docx.Document(file_path)
            for para in doc.paragraphs:
                text += para.text + "\n"
        except Exception as e:
            raise Exception(f"Error extracting DOCX: {str(e)}")
        return text
    
    @staticmethod
    async def analyze_resume(
        user_id: str,
        resume_text: str,
        linkedin_url: str = None,
        github_url: str = None
    ) -> Dict[str, Any]:
        """
        Analyze resume and generate comprehensive report
        """
        
        # Build analysis prompt
        prompt = f"""Analyze this resume comprehensively and extract the following information:

RESUME TEXT:
{resume_text}

ADDITIONAL PROFILE INFORMATION:
LinkedIn: {linkedin_url or 'Not provided'}
GitHub: {github_url or 'Not provided'}

Please analyze and provide a detailed assessment including:
1. Skills (both technical and soft skills)
2. Years of experience
3. Education background
4. Projects and achievements
5. Strengths and areas of expertise
6. Weaknesses or gaps
7. Improvement suggestions
8. Recommended job roles based on profile
9. Overall readiness score (0-100)

Be thorough and specific in your analysis."""

        schema = """{
  "extracted_skills": ["skill1", "skill2"],
  "experience_years": 2.5,
  "education": [
    {
      "degree": "Bachelor of Technology",
      "field": "Computer Science",
      "institution": "XYZ University",
      "year": "2022"
    }
  ],
  "projects": [
    {
      "title": "Project Name",
      "description": "Brief description",
      "technologies": ["tech1", "tech2"]
    }
  ],
  "strengths": ["strength1", "strength2"],
  "weaknesses": ["weakness1", "weakness2"],
  "improvement_suggestions": ["suggestion1", "suggestion2"],
  "recommended_roles": ["role1", "role2"],
  "readiness_score": 75.5,
  "detailed_analysis": "Comprehensive analysis text"
}"""
        
        try:
            # Use chunking for large resumes
            result = await groq_service.generate_structured_response(prompt, schema)
            
            # Calculate additional metrics
            analysis_data = {
                "id": str(uuid.uuid4()),
                "user_id": user_id,
                "readiness_score": result.get("readiness_score", 0),
                "extracted_skills": result.get("extracted_skills", []),
                "experience_years": result.get("experience_years", 0),
                "education": result.get("education", []),
                "projects": result.get("projects", []),
                "strengths": result.get("strengths", []),
                "weaknesses": result.get("weaknesses", []),
                "improvement_suggestions": result.get("improvement_suggestions", []),
                "recommended_roles": result.get("recommended_roles", []),
                "detailed_analysis": result.get("detailed_analysis", ""),
                "linkedin_url": linkedin_url,
                "github_url": github_url,
                "created_at": datetime.utcnow().isoformat()
            }
            
            # Save to database
            db_result = supabase.table('resume_analyses').insert(analysis_data).execute()
            
            # Update user profile with readiness score and skills
            supabase.table('users').update({
                "readiness_score": result.get("readiness_score", 0),
                "skills": result.get("extracted_skills", []),
                "updated_at": datetime.utcnow().isoformat()
            }).eq('id', user_id).execute()
            
            return analysis_data
            
        except Exception as e:
            raise Exception(f"Resume analysis failed: {str(e)}")
    
    @staticmethod
    async def get_job_match_score(resume_analysis: Dict, job_requirements: List[str], job_skills: List[str]) -> Dict[str, Any]:
        """
        Calculate match score between resume and job
        """
        user_skills = set([s.lower() for s in resume_analysis.get('extracted_skills', [])])
        required_skills = set([s.lower() for s in job_skills])
        
        # Calculate skill match
        matching_skills = user_skills.intersection(required_skills)
        skill_match_score = (len(matching_skills) / len(required_skills) * 100) if required_skills else 0
        
        # Use AI for comprehensive analysis
        prompt = f"""Analyze the match between this candidate and job:

CANDIDATE PROFILE:
- Skills: {', '.join(resume_analysis.get('extracted_skills', []))}
- Experience: {resume_analysis.get('experience_years', 0)} years
- Strengths: {', '.join(resume_analysis.get('strengths', []))}
- Projects: {len(resume_analysis.get('projects', []))} projects

JOB REQUIREMENTS:
{chr(10).join(job_requirements)}

Required Skills: {', '.join(job_skills)}

Provide:
1. Overall match score (0-100)
2. Matching skills
3. Missing skills
4. Why candidate is a good fit
5. Areas where candidate needs improvement
6. Recommendation (highly recommended, recommended, consider with training, not recommended)"""

        schema = """{
  "match_score": 85.5,
  "matching_skills": ["skill1", "skill2"],
  "missing_skills": ["skill3", "skill4"],
  "fit_reasons": ["reason1", "reason2"],
  "improvement_areas": ["area1", "area2"],
  "recommendation": "highly recommended",
  "detailed_feedback": "Comprehensive feedback text"
}"""
        
        try:
            result = await groq_service.generate_structured_response(prompt, schema)
            return result
        except Exception as e:
            # Fallback to basic scoring
            return {
                "match_score": skill_match_score,
                "matching_skills": list(matching_skills),
                "missing_skills": list(required_skills - user_skills),
                "fit_reasons": ["Skills match calculated"],
                "improvement_areas": ["Acquire missing skills"],
                "recommendation": "consider" if skill_match_score > 50 else "not recommended",
                "detailed_feedback": f"Basic skill match: {skill_match_score:.1f}%"
            }
    
    @staticmethod
    async def get_user_resume_analysis(user_id: str) -> Dict[str, Any]:
        """Get latest resume analysis for user"""
        try:
            result = supabase.table('resume_analyses')\
                .select('*')\
                .eq('user_id', user_id)\
                .order('created_at', desc=True)\
                .limit(1)\
                .execute()
            
            if result.data:
                return result.data[0]
            return None
        except Exception as e:
            raise Exception(f"Error fetching resume analysis: {str(e)}")


resume_service = ResumeService()