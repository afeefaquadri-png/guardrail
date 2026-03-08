"""Supabase client singleton used across the backend."""
import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

_client: Client | None = None


def get_supabase() -> Client:
    global _client
    if _client is None:
        url  = os.getenv("SUPABASE_URL", "")
        key  = os.getenv("SUPABASE_ANON_KEY", "")
        if not url or not key:
            raise RuntimeError("SUPABASE_URL / SUPABASE_ANON_KEY not set in environment.")
        _client = create_client(url, key)
    return _client
