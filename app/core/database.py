# app/core/database.py

from supabase import create_client
from app.core.config import Settings

settings = Settings()

supabase_url = settings.SUPABASE_URL
supabase_key = settings.SUPABASE_KEY

supabase = create_client(supabase_url, supabase_key)

# No init_db() required in supabase v1
