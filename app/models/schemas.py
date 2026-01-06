"""
app/models/schemas.py
Pydantic Models for Request/Response Validation
"""

from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# Enums
class UserRole(str, Enum):
    STUDENT = "student"
    RECRUITER = "recruiter"
    ADMIN = "admin"


class JobType(str, Enum):
    FULL_TIME = "full_time"
    INTERNSHIP = "internship"
    CONTRACT = "contract"
    PART_TIME = "part_time"


class ApplicationStatus(str, Enum):
    PENDING = "pending"
    REVIEWING = "reviewing"
    INTERVIEW = "interview"
    ACCEPTED = "accepted"
    REJECTED = "rejected"


class InterviewType(str, Enum):
    TECHNICAL = "technical"
    HR = "hr"
    BEHAVIORAL = "behavioral"
    CASE_STUDY = "case_study"


# Authentication Models
class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str = Field(..., min_length=2)
    role: UserRole = UserRole.STUDENT
    is_anonymous: bool = False


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]


# User Models
class UserProfile(BaseModel):
    id: str
    email: str
    full_name: str
    role: UserRole
    is_anonymous: bool
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    bio: Optional[str] = None
    skills: List[str] = []
    readiness_score: Optional[float] = None
    created_at: datetime
    updated_at: datetime


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    bio: Optional[str] = None
    skills: Optional[List[str]] = None


# Job Models
class JobCreate(BaseModel):
    title: str = Field(..., min_length=3)
    company: str
    description: str
    requirements: List[str]
    job_type: JobType
    location: str
    salary_range: Optional[str] = None
    skills_required: List[str]
    experience_level: str
    application_deadline: Optional[datetime] = None


class JobResponse(BaseModel):
    id: str
    title: str
    company: str
    description: str
    requirements: List[str]
    job_type: JobType
    location: str
    salary_range: Optional[str]
    skills_required: List[str]
    experience_level: str
    application_deadline: Optional[datetime]
    company_id: str
    created_at: datetime
    is_active: bool


class JobFilter(BaseModel):
    job_type: Optional[JobType] = None
    location: Optional[str] = None
    skills: Optional[List[str]] = None
    experience_level: Optional[str] = None
    search_query: Optional[str] = None


# Application Models
class ApplicationCreate(BaseModel):
    job_id: str
    cover_letter: Optional[str] = None


class ApplicationResponse(BaseModel):
    id: str
    job_id: str
    user_id: str
    status: ApplicationStatus
    cover_letter: Optional[str]
    applied_at: datetime
    updated_at: datetime
    job: Optional[JobResponse] = None


# Resume Analysis Models
class ResumeUpload(BaseModel):
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None


class ResumeAnalysisResponse(BaseModel):
    readiness_score: float = Field(..., ge=0, le=100)
    extracted_skills: List[str]
    experience_years: float
    education: List[Dict[str, str]]
    projects: List[Dict[str, str]]
    strengths: List[str]
    weaknesses: List[str]
    improvement_suggestions: List[str]
    recommended_roles: List[str]
    analysis_id: str
    created_at: datetime


# Interview Models
class InterviewSessionCreate(BaseModel):
    job_id: str
    interview_type: InterviewType
    company_name: str
    role: str
    job_description: str


class InterviewQuestion(BaseModel):
    question: str
    category: str
    difficulty: str


class InterviewAnswerSubmit(BaseModel):
    session_id: str
    question_id: str
    answer: str
    time_taken: int  # seconds


class InterviewFeedback(BaseModel):
    question: str
    user_answer: str
    score: float
    feedback: str
    suggestions: List[str]


class InterviewSessionReport(BaseModel):
    session_id: str
    overall_score: float
    technical_score: float
    communication_score: float
    confidence_score: float
    feedback_items: List[InterviewFeedback]
    strengths: List[str]
    areas_for_improvement: List[str]
    recommendations: List[str]
    completed_at: datetime


# Soft Skills Models
class GDSessionCreate(BaseModel):
    topic: str
    participant_count: int = Field(..., ge=2, le=10)


class GDResponse(BaseModel):
    session_id: str
    participant_id: str
    response_text: str


class SoftSkillsFeedback(BaseModel):
    communication_score: float
    confidence_score: float
    vocabulary_score: float
    clarity_score: float
    engagement_score: float
    overall_score: float
    detailed_feedback: str
    suggestions: List[str]


# Learning Path Models
class LearningPathRequest(BaseModel):
    target_role: str
    current_skills: List[str]
    preferred_timeline: str  # e.g., "3 months", "6 months"


class LearningResource(BaseModel):
    title: str
    type: str  # course, project, certification, book
    platform: str
    url: Optional[str]
    duration: str
    difficulty: str
    is_free: bool


class LearningPathResponse(BaseModel):
    path_id: str
    target_role: str
    current_level: str
    target_level: str
    estimated_duration: str
    skill_gaps: List[str]
    phases: List[Dict[str, Any]]
    recommended_resources: List[LearningResource]
    milestones: List[Dict[str, Any]]
    created_at: datetime


# Career Coach Models
class CareerQuestion(BaseModel):
    question: str
    context: Optional[str] = None


class CareerAdvice(BaseModel):
    question: str
    advice: str
    action_items: List[str]
    resources: List[str]
    timestamp: datetime


# Analytics Models
class ProgressStats(BaseModel):
    readiness_score: float
    interviews_completed: int
    applications_sent: int
    skills_acquired: int
    learning_hours: float
    improvement_rate: float


class SkillGap(BaseModel):
    skill: str
    current_level: float
    target_level: float
    gap: float
    priority: str


class CareerDashboard(BaseModel):
    user_id: str
    progress_stats: ProgressStats
    skill_gaps: List[SkillGap]
    recent_interviews: List[Dict[str, Any]]
    recommended_jobs: List[JobResponse]
    learning_progress: Dict[str, Any]
    next_steps: List[str]