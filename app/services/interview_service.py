"""
app/services/interview_service.py
AI-Powered Interview Simulation Service
"""

import json
import uuid
from typing import Dict, List, Any
from datetime import datetime

from app.services.groq_service import groq_service
from app.core.database import supabase


class InterviewService:
    
    @staticmethod
    async def create_interview_session(
        user_id: str,
        job_id: str,
        interview_type: str,
        company_name: str,
        role: str,
        job_description: str
    ) -> Dict[str, Any]:
        """
        Create a new interview session with AI-generated questions
        """
        
        # Generate questions based on job and type
        questions = await InterviewService._generate_interview_questions(
            interview_type=interview_type,
            company_name=company_name,
            role=role,
            job_description=job_description
        )
        
        session_id = str(uuid.uuid4())
        
        session_data = {
            "id": session_id,
            "user_id": user_id,
            "job_id": job_id,
            "interview_type": interview_type,
            "company_name": company_name,
            "role": role,
            "questions": questions,
            "status": "in_progress",
            "created_at": datetime.utcnow().isoformat(),
            "started_at": datetime.utcnow().isoformat()
        }
        
        # Save session
        supabase.table('interview_sessions').insert(session_data).execute()
        
        return {
            "session_id": session_id,
            "questions": questions,
            "total_questions": len(questions)
        }
    
    @staticmethod
    async def _generate_interview_questions(
        interview_type: str,
        company_name: str,
        role: str,
        job_description: str,
        num_questions: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Generate interview questions using AI
        """
        
        type_prompts = {
            "technical": f"technical and coding questions for a {role} position",
            "hr": f"HR and behavioral questions for a {role} position",
            "behavioral": f"behavioral and situational questions for a {role} position",
            "case_study": f"case study and problem-solving questions for a {role} position"
        }
        
        prompt = f"""Generate {num_questions} interview questions for:
Company: {company_name}
Role: {role}
Interview Type: {interview_type}

Job Description:
{job_description}

Generate {type_prompts.get(interview_type, 'general interview questions')}.

For each question provide:
1. The question text
2. Category (e.g., algorithms, system design, leadership, problem-solving)
3. Difficulty level (easy, medium, hard)
4. Key points the answer should cover
5. Evaluation criteria

Make questions realistic and relevant to the role and company."""

        schema = """{
  "questions": [
    {
      "id": "q1",
      "question": "Question text here",
      "category": "Category name",
      "difficulty": "medium",
      "key_points": ["point1", "point2"],
      "evaluation_criteria": ["criteria1", "criteria2"]
    }
  ]
}"""
        
        try:
            result = await groq_service.generate_structured_response(prompt, schema)
            questions = result.get("questions", [])
            
            # Add unique IDs if not present
            for i, q in enumerate(questions):
                if "id" not in q:
                    q["id"] = f"q{i+1}"
            
            return questions
        except Exception as e:
            raise Exception(f"Failed to generate questions: {str(e)}")
    
    @staticmethod
    async def submit_answer(
        session_id: str,
        question_id: str,
        answer: str,
        time_taken: int
    ) -> Dict[str, Any]:
        """
        Submit and evaluate an interview answer
        """
        
        # Get session and question details
        session = supabase.table('interview_sessions').select('*').eq('id', session_id).execute()
        
        if not session.data:
            raise Exception("Interview session not found")
        
        session_data = session.data[0]
        questions = session_data.get('questions', [])
        
        # Find the specific question
        question = next((q for q in questions if q['id'] == question_id), None)
        if not question:
            raise Exception("Question not found")
        
        # Evaluate answer using AI
        evaluation = await InterviewService._evaluate_answer(
            question=question,
            answer=answer,
            interview_type=session_data['interview_type'],
            role=session_data['role']
        )
        
        # Save answer
        answer_data = {
            "id": str(uuid.uuid4()),
            "session_id": session_id,
            "question_id": question_id,
            "question_text": question['question'],
            "answer": answer,
            "time_taken": time_taken,
            "score": evaluation['score'],
            "feedback": evaluation['feedback'],
            "suggestions": evaluation['suggestions'],
            "created_at": datetime.utcnow().isoformat()
        }
        
        supabase.table('interview_answers').insert(answer_data).execute()
        
        return evaluation
    
    @staticmethod
    async def _evaluate_answer(
        question: Dict,
        answer: str,
        interview_type: str,
        role: str
    ) -> Dict[str, Any]:
        """
        Evaluate interview answer using AI
        """
        
        prompt = f"""Evaluate this interview answer:

QUESTION: {question['question']}
Category: {question['category']}
Difficulty: {question['difficulty']}
Key Points Expected: {', '.join(question.get('key_points', []))}

CANDIDATE'S ANSWER:
{answer}

Interview Type: {interview_type}
Role: {role}

Provide detailed evaluation:
1. Score (0-100)
2. What was good about the answer
3. What was missing or could be improved
4. Specific suggestions for improvement
5. Communication quality assessment
6. Technical accuracy (if applicable)
7. Whether answer demonstrates required competency"""

        schema = """{
  "score": 85.5,
  "strengths": ["strength1", "strength2"],
  "weaknesses": ["weakness1", "weakness2"],
  "feedback": "Detailed feedback text",
  "suggestions": ["suggestion1", "suggestion2"],
  "communication_score": 80.0,
  "technical_accuracy": 90.0,
  "demonstrates_competency": true
}"""
        
        try:
            result = await groq_service.generate_structured_response(prompt, schema)
            return result
        except Exception as e:
            return {
                "score": 50.0,
                "strengths": ["Answer provided"],
                "weaknesses": ["Unable to fully evaluate"],
                "feedback": f"Evaluation error: {str(e)}",
                "suggestions": ["Try again"],
                "communication_score": 50.0,
                "technical_accuracy": 50.0,
                "demonstrates_competency": False
            }
    
    @staticmethod
    async def complete_interview(session_id: str) -> Dict[str, Any]:
        """
        Complete interview session and generate comprehensive report
        """
        
        # Get session and all answers
        session = supabase.table('interview_sessions').select('*').eq('id', session_id).execute()
        answers = supabase.table('interview_answers').select('*').eq('session_id', session_id).execute()
        
        if not session.data:
            raise Exception("Interview session not found")
        
        session_data = session.data[0]
        answers_data = answers.data
        
        # Calculate scores
        if not answers_data:
            raise Exception("No answers submitted")
        
        scores = [a['score'] for a in answers_data]
        overall_score = sum(scores) / len(scores)
        
        communication_scores = [a.get('feedback', {}).get('communication_score', 70) for a in answers_data]
        avg_communication = sum(communication_scores) / len(communication_scores) if communication_scores else 70
        
        # Generate comprehensive report using AI
        report = await InterviewService._generate_interview_report(
            session_data=session_data,
            answers_data=answers_data,
            overall_score=overall_score
        )
        
        # Update session
        supabase.table('interview_sessions').update({
            "status": "completed",
            "completed_at": datetime.utcnow().isoformat(),
            "overall_score": overall_score,
            "report": report
        }).eq('id', session_id).execute()
        
        return report
    
    @staticmethod
    async def _generate_interview_report(
        session_data: Dict,
        answers_data: List[Dict],
        overall_score: float
    ) -> Dict[str, Any]:
        """
        Generate comprehensive interview report
        """
        
        answers_summary = "\n".join([
            f"Q: {a['question_text']}\nA: {a['answer'][:200]}...\nScore: {a['score']}"
            for a in answers_data[:5]  # Limit to avoid token limits
        ])
        
        prompt = f"""Generate a comprehensive interview performance report:

INTERVIEW DETAILS:
Company: {session_data['company_name']}
Role: {session_data['role']}
Type: {session_data['interview_type']}
Questions Answered: {len(answers_data)}
Overall Score: {overall_score:.1f}

SAMPLE ANSWERS:
{answers_summary}

Provide a detailed report including:
1. Overall performance assessment
2. Key strengths demonstrated
3. Areas for improvement
4. Specific recommendations
5. Technical competency rating
6. Communication skills rating
7. Confidence level assessment
8. Readiness for this role
9. Next steps and practice suggestions"""

        schema = """{
  "overall_assessment": "Comprehensive assessment text",
  "strengths": ["strength1", "strength2"],
  "areas_for_improvement": ["area1", "area2"],
  "recommendations": ["recommendation1", "recommendation2"],
  "technical_score": 85.0,
  "communication_score": 80.0,
  "confidence_score": 75.0,
  "overall_score": 80.0,
  "readiness_level": "ready/needs_practice/not_ready",
  "next_steps": ["step1", "step2"]
}"""
        
        try:
            result = await groq_service.generate_structured_response(prompt, schema)
            result['session_id'] = session_data['id']
            result['completed_at'] = datetime.utcnow().isoformat()
            return result
        except Exception as e:
            return {
                "overall_assessment": "Report generation in progress",
                "strengths": ["Completed interview"],
                "areas_for_improvement": ["Continue practicing"],
                "recommendations": ["Review feedback"],
                "technical_score": overall_score,
                "communication_score": overall_score,
                "confidence_score": overall_score,
                "overall_score": overall_score,
                "readiness_level": "needs_practice",
                "next_steps": ["Review answers", "Practice more"],
                "session_id": session_data['id'],
                "completed_at": datetime.utcnow().isoformat()
            }
    
    @staticmethod
    async def process_audio_answer(audio_file_path: str) -> str:
        """
        Transcribe audio answer to text
        """
        try:
            transcription = await groq_service.transcribe_audio(audio_file_path)
            return transcription
        except Exception as e:
            raise Exception(f"Audio transcription failed: {str(e)}")


interview_service = InterviewService()