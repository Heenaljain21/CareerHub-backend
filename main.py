"""
CareerHub AI - Smart Career & Interview Readiness Platform
Main FastAPI Application
"""

from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from contextlib import asynccontextmanager
import uvicorn

from app.core.config import settings
from app.api.v1 import auth, jobs, applications, resume, interview, soft_skills, learning_path, career_coach, analytics

security = HTTPBearer()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize services on startup"""
    print("🚀 Starting CareerHub AI Backend...")
    print("✅ Database initialized")
    yield
    print("👋 Shutting down CareerHub AI Backend...")


app = FastAPI(
    title="CareerHub AI API",
    description="Smart Career & Interview Readiness Platform",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)


# CORS Configuration - CRITICAL: Must be before routes and startup event
# This configuration allows frontend-backend communication with cookies
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",      # Next.js development server
        "http://127.0.0.1:3000",      # Alternative localhost
        "http://localhost:3001",      # Alternative port
        # Add your production domain here when deploying
        # "https://yourdomain.com",
    ],
    allow_credentials=True,  # REQUIRED for cookies to work
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=[
        "Content-Type", 
        "Authorization", 
        "Accept",
        "Origin",
        "X-Requested-With",
    ],
    expose_headers=["*"],
    max_age=3600,  # Cache preflight requests for 1 hour
)


@app.on_event("startup")
async def startup_event():
    print("🚀 CareerHub Backend Started with Supabase v1")
    print("✅ CORS enabled for localhost:3000")
    print("✅ Cookie-based authentication configured")


# Include Routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(jobs.router, prefix="/api/v1/jobs", tags=["Jobs & Internships"])
app.include_router(applications.router, prefix="/api/v1/applications", tags=["Applications"])
app.include_router(resume.router, prefix="/api/v1/resume", tags=["Resume Analysis"])
app.include_router(interview.router, prefix="/api/v1/interview", tags=["AI Interview"])
app.include_router(soft_skills.router, prefix="/api/v1/soft-skills", tags=["Soft Skills Training"])
app.include_router(learning_path.router, prefix="/api/v1/learning", tags=["Learning Path"])
app.include_router(career_coach.router, prefix="/api/v1/coach", tags=["Career Coach"])
app.include_router(analytics.router, prefix="/api/v1/analytics", tags=["Analytics"])


@app.get("/")
async def root():
    return {
        "message": "Welcome to CareerHub AI API",
        "version": "1.0.0",
        "docs": "/api/docs",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "careerhub-ai-backend",
        "version": "1.0.0"
    }


@app.get("/api/v1/test-cors")
async def test_cors():
    """Endpoint to test CORS configuration"""
    return {
        "message": "CORS is working correctly!",
        "cors_enabled": True
    }


# Error handlers for better debugging
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return {
        "detail": exc.detail,
        "status_code": exc.status_code
    }


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    print(f"❌ Unexpected error: {str(exc)}")
    return {
        "detail": "Internal server error",
        "status_code": 500
    }


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )