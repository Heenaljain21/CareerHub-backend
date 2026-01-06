"""
app/services/soft_skills_service.py
Soft Skills Training and Group Discussion Service
"""

import json
import uuid
from typing import Dict, List, Any
from datetime import datetime

from app.services.groq_service import groq_service
from app.core.database import supabase


class SoftSkillsService:
    
    @staticmethod
    async def create_gd_session(
        user_id: str,
        topic: str,
        participant_count: int = 5
    ) -> Dict[str, Any]:
        """
        Create a Group Discussion simulation session
        """
        
        # Generate GD scenario and AI participants
        scenario = await SoftSkillsService._generate_gd_scenario(topic, participant_count)
        
        session_id = str(uuid.uuid4())
        
        session_data = {
            "id": session_id,
            "user_id": user_id,
            "topic": topic,
            "participant_count": participant_count,
            "scenario": scenario,
            "status": "active",
            "created_at": datetime.utcnow().isoformat()
        }
        
        supabase.table('gd_sessions').insert(session_data).execute()
        
        return {
            "session_id": session_id,
            "topic": topic,
            "scenario": scenario,
            "instructions": "Participate in the group discussion. Express your views clearly and listen to others."
        }
    
    @staticmethod
    async def _generate_gd_scenario(topic: str, participant_count: int) -> Dict[str, Any]:
        """
        Generate GD scenario with AI participants and their stances
        """
        
        prompt = f"""Create a Group Discussion scenario for the topic: "{topic}"

Generate:
1. Brief context/background (2-3 sentences)
2. Key discussion points (5-6 points)
3. {participant_count - 1} AI participant profiles with their likely stances
4. Opening statement to start the discussion

Make it realistic and engaging."""

        schema = """{
  "context": "Background information about the topic",
  "key_points": ["point1", "point2", "point3"],
  "ai_participants": [
    {
      "name": "Participant A",
      "stance": "supportive/neutral/critical",
      "key_argument": "Their main argument"
    }
  ],
  "opening_statement": "Opening statement to start discussion"
}"""
        
        result = await groq_service.generate_structured_response(prompt, schema)
        return result
    
    @staticmethod
    async def submit_gd_response(
        session_id: str,
        user_response: str,
        is_audio: bool = False,
        audio_file_path: str = None
    ) -> Dict[str, Any]:
        """
        Submit user's GD response and get AI participants' reactions
        """
        
        # If audio, transcribe first
        if is_audio and audio_file_path:
            user_response = await groq_service.transcribe_audio(audio_file_path)
        
        # Get session
        session = supabase.table('gd_sessions').select('*').eq('id', session_id).execute()
        
        if not session.data:
            raise Exception("GD session not found")
        
        session_data = session.data[0]
        
        # Analyze user's response
        analysis = await SoftSkillsService._analyze_gd_contribution(
            topic=session_data['topic'],
            user_response=user_response,
            scenario=session_data['scenario']
        )
        
        # Generate AI participants' responses
        ai_responses = await SoftSkillsService._generate_ai_responses(
            topic=session_data['topic'],
            user_response=user_response,
            scenario=session_data['scenario']
        )
        
        # Save interaction
        interaction_data = {
            "id": str(uuid.uuid4()),
            "session_id": session_id,
            "user_response": user_response,
            "ai_responses": ai_responses,
            "analysis": analysis,
            "created_at": datetime.utcnow().isoformat()
        }
        
        supabase.table('gd_interactions').insert(interaction_data).execute()
        
        return {
            "your_response": user_response,
            "analysis": analysis,
            "ai_responses": ai_responses
        }
    
    @staticmethod
    async def _analyze_gd_contribution(
        topic: str,
        user_response: str,
        scenario: Dict
    ) -> Dict[str, Any]:
        """
        Analyze user's GD contribution
        """
        
        prompt = f"""Analyze this Group Discussion contribution:

TOPIC: {topic}
CONTEXT: {scenario.get('context', '')}

USER'S CONTRIBUTION:
{user_response}

Evaluate:
1. Content quality (relevance, depth, originality)
2. Communication clarity
3. Confidence level
4. Body language cues (from text tone)
5. Listening and building on others' points
6. Leadership qualities shown
7. Teamwork and collaboration
8. Overall effectiveness

Provide scores (0-100) and specific feedback."""

        schema = """{
  "content_quality_score": 85.0,
  "communication_score": 80.0,
  "confidence_score": 75.0,
  "collaboration_score": 70.0,
  "overall_score": 77.5,
  "strengths": ["strength1", "strength2"],
  "improvements": ["area1", "area2"],
  "detailed_feedback": "Comprehensive feedback",
  "suggestions": ["suggestion1", "suggestion2"]
}"""
        
        result = await groq_service.generate_structured_response(prompt, schema)
        return result
    
    @staticmethod
    async def _generate_ai_responses(
        topic: str,
        user_response: str,
        scenario: Dict
    ) -> List[Dict[str, str]]:
        """
        Generate AI participants' responses
        """
        
        ai_participants = scenario.get('ai_participants', [])
        
        prompt = f"""Generate responses from AI participants in a group discussion:

TOPIC: {topic}
USER JUST SAID: {user_response}

AI PARTICIPANTS:
{json.dumps(ai_participants, indent=2)}

Generate 2-3 responses from different AI participants that:
1. React to what the user said
2. Add new perspectives
3. Keep the discussion moving
4. Show different viewpoints"""

        schema = """{
  "responses": [
    {
      "participant": "Participant A",
      "response": "Their response text"
    }
  ]
}"""
        
        result = await groq_service.generate_structured_response(prompt, schema)
        return result.get('responses', [])
    
    @staticmethod
    async def complete_gd_session(session_id: str) -> Dict[str, Any]:
        """
        Complete GD session and generate report
        """
        
        # Get session and all interactions
        session = supabase.table('gd_sessions').select('*').eq('id', session_id).execute()
        interactions = supabase.table('gd_interactions').select('*').eq('session_id', session_id).execute()
        
        if not session.data:
            raise Exception("GD session not found")
        
        session_data = session.data[0]
        interactions_data = interactions.data
        
        # Generate comprehensive report
        report = await SoftSkillsService._generate_gd_report(session_data, interactions_data)
        
        # Update session
        supabase.table('gd_sessions').update({
            "status": "completed",
            "completed_at": datetime.utcnow().isoformat(),
            "report": report
        }).eq('id', session_id).execute()
        
        return report
    
    @staticmethod
    async def _generate_gd_report(
        session_data: Dict,
        interactions_data: List[Dict]
    ) -> Dict[str, Any]:
        """
        Generate comprehensive GD performance report
        """
        
        if not interactions_data:
            raise Exception("No interactions found")
        
        # Calculate average scores
        all_analyses = [i['analysis'] for i in interactions_data if 'analysis' in i]
        
        avg_content = sum([a.get('content_quality_score', 0) for a in all_analyses]) / len(all_analyses)
        avg_communication = sum([a.get('communication_score', 0) for a in all_analyses]) / len(all_analyses)
        avg_confidence = sum([a.get('confidence_score', 0) for a in all_analyses]) / len(all_analyses)
        avg_collaboration = sum([a.get('collaboration_score', 0) for a in all_analyses]) / len(all_analyses)
        
        contributions_summary = "\n".join([
            f"Contribution {i+1}: {inter['user_response'][:150]}..."
            for i, inter in enumerate(interactions_data[:5])
        ])
        
        prompt = f"""Generate a comprehensive Group Discussion performance report:

TOPIC: {session_data['topic']}
TOTAL CONTRIBUTIONS: {len(interactions_data)}

AVERAGE SCORES:
- Content Quality: {avg_content:.1f}
- Communication: {avg_communication:.1f}
- Confidence: {avg_confidence:.1f}
- Collaboration: {avg_collaboration:.1f}

SAMPLE CONTRIBUTIONS:
{contributions_summary}

Provide detailed assessment of:
1. Overall GD performance
2. Communication skills
3. Content contribution quality
4. Team collaboration ability
5. Leadership potential
6. Areas of excellence
7. Areas needing improvement
8. Specific recommendations"""

        schema = """{
  "overall_score": 80.0,
  "content_quality": 85.0,
  "communication_skills": 80.0,
  "confidence_level": 75.0,
  "collaboration": 78.0,
  "leadership_potential": "high/medium/low",
  "key_strengths": ["strength1", "strength2"],
  "improvement_areas": ["area1", "area2"],
  "detailed_assessment": "Comprehensive assessment text",
  "recommendations": ["recommendation1", "recommendation2"],
  "next_steps": ["step1", "step2"]
}"""
        
        result = await groq_service.generate_structured_response(prompt, schema)
        result['session_id'] = session_data['id']
        result['completed_at'] = datetime.utcnow().isoformat()
        return result
    
    @staticmethod
    async def practice_communication(
        user_id: str,
        practice_type: str,  # presentation, elevator_pitch, negotiation
        context: str
    ) -> Dict[str, Any]:
        """
        Practice specific communication scenarios
        """
        
        prompt = f"""Create a communication practice scenario:

TYPE: {practice_type}
CONTEXT: {context}

Generate:
1. Scenario description
2. Your role and objective
3. Key points to cover
4. Evaluation criteria
5. Tips for success"""

        schema = """{
  "scenario": "Scenario description",
  "your_role": "Your role in this scenario",
  "objective": "What you need to achieve",
  "key_points": ["point1", "point2"],
  "evaluation_criteria": ["criteria1", "criteria2"],
  "tips": ["tip1", "tip2"],
  "time_limit": "2 minutes"
}"""
        
        result = await groq_service.generate_structured_response(prompt, schema)
        
        # Save practice session
        practice_id = str(uuid.uuid4())
        supabase.table('communication_practice').insert({
            "id": practice_id,
            "user_id": user_id,
            "practice_type": practice_type,
            "scenario": result,
            "created_at": datetime.utcnow().isoformat()
        }).execute()
        
        result['practice_id'] = practice_id
        return result
    
    @staticmethod
    async def evaluate_communication(
        practice_id: str,
        user_response: str,
        audio_file_path: str = None
    ) -> Dict[str, Any]:
        """
        Evaluate communication practice performance
        """
        
        # Transcribe if audio
        if audio_file_path:
            user_response = await groq_service.transcribe_audio(audio_file_path)
        
        # Get practice details
        practice = supabase.table('communication_practice').select('*').eq('id', practice_id).execute()
        
        if not practice.data:
            raise Exception("Practice session not found")
        
        scenario = practice.data[0]['scenario']
        
        prompt = f"""Evaluate this communication performance:

SCENARIO: {scenario.get('scenario', '')}
OBJECTIVE: {scenario.get('objective', '')}
KEY POINTS TO COVER: {', '.join(scenario.get('key_points', []))}

USER'S RESPONSE:
{user_response}

Evaluate:
1. Content completeness
2. Clarity and structure
3. Persuasiveness
4. Confidence and tone
5. Professional language use
6. Achievement of objective

Provide detailed feedback and score."""

        schema = """{
  "overall_score": 85.0,
  "content_score": 80.0,
  "clarity_score": 85.0,
  "persuasiveness_score": 82.0,
  "confidence_score": 78.0,
  "professionalism_score": 88.0,
  "objective_achieved": true,
  "strengths": ["strength1", "strength2"],
  "improvements": ["area1", "area2"],
  "detailed_feedback": "Comprehensive feedback",
  "suggestions": ["suggestion1", "suggestion2"]
}"""
        
        result = await groq_service.generate_structured_response(prompt, schema)
        
        # Save evaluation
        supabase.table('communication_practice').update({
            "user_response": user_response,
            "evaluation": result,
            "completed_at": datetime.utcnow().isoformat()
        }).eq('id', practice_id).execute()
        
        return result


soft_skills_service = SoftSkillsService()