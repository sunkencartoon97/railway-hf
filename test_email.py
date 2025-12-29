import os
from dotenv import load_dotenv
import smtplib
from email.message import EmailMessage

# 1. Load the secret file (.env)
load_dotenv()

# --- CORRECT SYNTAX ---
# We ask for the "Key Name", NOT the value.
EMAIL = os.getenv("MAIL_USERNAME")
PASSWORD = os.getenv("MAIL_PASSWORD")

# Clean up password (remove spaces if you copied them from Google)
if PASSWORD:
    PASSWORD = PASSWORD.replace(" ", "")

print(f"Attempting to send as: {EMAIL}")

if not EMAIL or not PASSWORD:
    print("❌ ERROR: Credentials not found.")
    print("Please check your .env file.")
    exit()

# 2. Build Message
msg = EmailMessage()
msg.set_content("If you see this, your Email System is FIXED!")
msg["Subject"] = "Railway System Test - Success"
msg["From"] = EMAIL
msg["To"] = EMAIL 

# 3. Send
try:
    print("Connecting to Gmail...")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(EMAIL, PASSWORD)
        server.send_message(msg)
    print("✅ SUCCESS! Email sent successfully.")
except Exception as e:
    print(f"❌ FAILED: {e}")