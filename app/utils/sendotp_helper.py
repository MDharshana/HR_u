import os
import secrets
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv
from passlib.context import CryptContext
from datetime import datetime, timedelta

load_dotenv()   
pwd_context = CryptContext(schemes=["argon2"],deprecated="auto")

OTP_EXPIRY_MINUTES = 10

def generate_otp() -> str:
    return str(secrets.randbelow(10**6)).zfill(6)

def is_otp_expired(created_at: datetime) -> bool:
    return datetime.utcnow() > created_at + timedelta(minutes=OTP_EXPIRY_MINUTES)


def send_otp_email(to_email: str, otp: str):
    msg = EmailMessage()
    msg["Subject"] = "Password Reset OTP"
    msg["From"] = os.getenv("SMTP_USERNAME") 
    msg["To"] = to_email

    msg.set_content(
        f"""
Your OTP for password reset is: {otp}

This OTP is valid for 10 minutes.
If you did not request this, please ignore this email.
        """
    )
    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
          server.starttls()
          server.login(os.getenv("SMTP_EMAIL"), os.getenv("SMTP_PASSWORD"))
          server.send_message(msg)
          print("OTP email sent successfully ✅")

    except Exception as e:
        print("Email sending failed ❌", e)
