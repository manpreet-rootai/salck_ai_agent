import uuid
import time
from datetime import datetime
from supabase import create_client, Client
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Constants
SESSION_TIMEOUT_SECONDS = 15 * 60  # 15 minutes
session_store = {}  # In-memory session tracking


def is_session_active(user_id: str) -> bool:
    """Check if the user's session is still active based on last activity timestamp."""
    session = session_store.get(user_id)
    return bool(session and time.time() - session["last_active"] <= SESSION_TIMEOUT_SECONDS)


def create_or_get_session(user_id: str) -> str:
    """
    Ensures a session exists and is active. Creates a new one if expired or nonexistent.
    Returns the current session ID.
    """
    now = time.time()
    if not is_session_active(user_id):
        session_store[user_id] = {
            "session_id": str(uuid.uuid4()),
            "last_active": now,
            "history": []
        }
    else:
        session_store[user_id]["last_active"] = now
    return session_store[user_id]["session_id"]


def update_session(user_id: str, prompt: str, response: str):
    """Updates session history and timestamp."""
    session_id = create_or_get_session(user_id)
    session_store[user_id]["history"].append({"prompt": prompt, "response": response})
    print(f"📝 Updated session for {user_id} (session_id: {session_id})")


def get_session_history(user_id: str):
    """Returns the full history of a session."""
    return session_store.get(user_id, {}).get("history", [])


def get_session_id(user_id: str):
    """Returns the current session ID if exists."""
    return session_store.get(user_id, {}).get("session_id")


def log_message_to_supabase(user_id: str, input_text: str, output_text: str):
    """
    Logs a message + response into Supabase `ai_logs` table with session tracking.
    Ensures logs are grouped by session.
    """
    try:
        session_id = create_or_get_session(user_id)

        log_entry = {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "session_id": session_id,
            "message": input_text,
            "ai_response": output_text,
            "created_at": datetime.utcnow().isoformat()
        }

        response = supabase.table("ai_logs").insert(log_entry).execute()

        if response.data:
            print("✅ Supabase log saved:", response.data)
        else:
            print("⚠️ Supabase log insert may have failed:", response)

    except Exception as e:
        print("🚨 Error logging to Supabase:", str(e))
