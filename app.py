import os
import io 
import requests
import pdfplumber
from PIL import Image
import pytesseract
import traceback
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from dotenv import load_dotenv
from claude_agent import get_claude_response, reset_user_session
from supabase_client import log_message_to_supabase, is_session_active, update_session
from datetime import datetime

# Load environment variables
load_dotenv()
# Initialize Slack app
app = App(token=os.getenv("SLACK_BOT_TOKEN"))

def download_file(file_url):
    """Download a file from Slack using bot token."""
    headers = {"Authorization": f"Bearer {os.getenv('SLACK_BOT_TOKEN')}"}
    r = requests.get(file_url, headers=headers)
    return r.content

def extract_text_from_file(file_bytes, file_type):
    """Extract text from PDFs, images, or text files."""
    if file_type == "pdf":
        with open("temp.pdf", "wb") as f:
            f.write(file_bytes)
        text = ""
        with pdfplumber.open("temp.pdf") as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
        return text

    elif file_type in ["jpg", "jpeg", "png"]:
        img = Image.open(io.BytesIO(file_bytes))
        text = pytesseract.image_to_string(img)
        return text

    else:  # txt, docx, etc.
        return file_bytes.decode("utf-8", errors="ignore")

# 🔹 Handle @mention to start a session
@app.event("app_mention")
def handle_app_mention(event, say):
    user_id = event.get("user")
    text = event.get("text")

    print(f"📥 Mentioned by {user_id}: {text}")

    try:
        # Get Claude's reply
        response = get_claude_response(user_id, text)
        say(response)

        # Log and update session
        update_session(user_id, text, response)
        log_message_to_supabase(user_id=user_id, input_text=text, output_text=response)

    except Exception as e:
        print("🚨 Claude error:", traceback.format_exc())
        say("⚠️ Something went wrong while talking to Claude.")

# 🔹 Handle direct messages or replies in active session
@app.event("message")
def handle_message(event, say):
    user_id = event.get("user")
    text = event.get("text")
    bot_id = event.get("bot_id")
    channel_type = event.get("channel_type")  # "im" means DM

    # Ignore system/bot messages
    if bot_id or not user_id:
        return

    if is_session_active(user_id) or channel_type == "im":
        try:
            response = get_claude_response(user_id, text)
            say(response)

            update_session(user_id, text, response)
            log_message_to_supabase(user_id=user_id, input_text=text, output_text=response)

        except Exception as e:
            print("🚨 Claude error:", traceback.format_exc())
            say("⚠️ Something went wrong while talking to Claude.")
    else:
        say(" Hi! 👋 What equipment would you like to rent?")
        reset_user_session(user_id)

# 🔹 App Home Tab — private window for the user
@app.event("app_home_opened")
def handle_app_home(event, client, logger):
    user_id = event.get("user")

    try:
        client.views_publish(
            user_id=user_id,
            view={
                "type": "home",
                "blocks": [
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": f"👋 Hey <@{user_id}>! I'm your AI assistant.\nType anything in this window, and I'll respond."
                        }
                    },
                    {"type": "divider"},
                    {
                        "type": "context",
                        "elements": [
                            {
                                "type": "mrkdwn",
                                "text": "Your chat is private and session-based. Sessions expire after 15 minutes of inactivity."
                            }
                        ]
                    }
                ]
            }
        )
    except Exception as e:
        logger.error(f"❌ Failed to publish App Home: {traceback.format_exc()}")

# 🔹 Start the bot
if __name__ == "__main__":
    SocketModeHandler(app, os.getenv("SLACK_APP_TOKEN")).start()
