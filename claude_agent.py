from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
import os
from dotenv import load_dotenv
from typing import Dict, List
from datetime import datetime, timedelta

load_dotenv()

claude = ChatAnthropic(
    model="claude-3-haiku-20240307",
    api_key=os.getenv("CLAUDE_API_KEY")
)

# Stores user_id: (last_active_time, [chat_history])
session_histories: Dict[str, Dict] = {}

# Timeout setting in minutes (used if accessed outside main.py)
SESSION_TIMEOUT_MINUTES = 15

system_prompt = SystemMessage(content="""
You are a helpful whose name is Root.Ai Assistant, intelligent assistant integrated into Slack.
You must respond clearly and helpfully to every user prompt — whether it's a question, joke request, task, casual chat, or anything else.
You never say "I can't help with that" unless it's illegal or violates policy. Be creative, friendly, and proactive.
""")

def get_claude_response(user_id: str, prompt: str) -> str:
    # Initialize new session if not present or expired
    if user_id not in session_histories or session_expired(user_id):
        reset_user_session(user_id)
        session_histories[user_id] = {
            "last_active": datetime.utcnow(),
            "history": [system_prompt]
        }

    # Add human message
    session_histories[user_id]["history"].append(HumanMessage(content=prompt))
    session_histories[user_id]["last_active"] = datetime.utcnow()

    # Get Claude's response
    response = claude.invoke(session_histories[user_id]["history"])

    # Add Claude's reply to history
    session_histories[user_id]["history"].append(response)

    return response.content

def reset_user_session(user_id: str):
    if user_id in session_histories:
        del session_histories[user_id]

def session_expired(user_id: str) -> bool:
    if user_id not in session_histories:
        return True
    last_active = session_histories[user_id]["last_active"]
    return datetime.utcnow() - last_active > timedelta(minutes=SESSION_TIMEOUT_MINUTES)
