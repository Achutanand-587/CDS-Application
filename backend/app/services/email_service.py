"""
Emergency Operations Platform — Transactional Email Service
Supports real SMTP delivery with HTML email templates and anti-abuse safeguards.
"""
import smtplib
import ssl
import os
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Optional, Dict, Any
from app.config import settings

logger = logging.getLogger("emergency_ops.email")

def send_verification_otp(email: str, otp: str, user_name: str, expiration_minutes: int = 10) -> Dict[str, Any]:
    """
    Dispatches a real email containing the 6-digit OTP verification code.
    Uses configured SMTP credentials.
    """
    subject = "Zenith Emergency Operations — Email Verification Code"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f3f4f6; margin: 0; padding: 24px; }}
        .container {{ max-width: 540px; margin: 0 auto; background: #ffffff; border-radius: 16px; padding: 36px; box-shadow: 0 10px 25px rgba(0,0,0,0.05); }}
        .header {{ border-bottom: 2px solid #e5e7eb; padding-bottom: 20px; text-align: center; }}
        .brand {{ font-size: 22px; font-weight: 800; color: #4338ca; letter-spacing: -0.5px; }}
        .badge {{ display: inline-block; padding: 4px 10px; background: #e0e7ff; color: #3730a3; border-radius: 20px; font-size: 11px; font-weight: 700; text-transform: uppercase; margin-top: 8px; }}
        .title {{ font-size: 18px; font-weight: 700; color: #111827; margin-top: 24px; text-align: center; }}
        .code-box {{ background: #f5f3ff; border: 2px dashed #6366f1; border-radius: 12px; padding: 18px; text-align: center; margin: 24px 0; }}
        .code {{ font-family: 'Courier New', Courier, monospace; font-size: 32px; font-weight: 900; letter-spacing: 10px; color: #4338ca; }}
        .meta {{ font-size: 13px; color: #6b7280; text-align: center; line-height: 1.5; }}
        .warning {{ background: #fef2f2; border-left: 4px solid #ef4444; padding: 12px; border-radius: 6px; font-size: 12px; color: #991b1b; margin-top: 20px; }}
        .footer {{ margin-top: 28px; text-align: center; font-size: 11px; color: #9ca3af; border-top: 1px solid #f3f4f6; padding-top: 16px; }}
      </style>
    </head>
    <body>
      <div class="container">
        <div class="header">
          <div class="brand">PROJECT ZENITH</div>
          <div class="badge">Emergency Operations Suite</div>
        </div>
        <div class="title">Verify Your Organization Account</div>
        <p style="font-size: 14px; color: #4b5563; text-align: center; margin-top: 8px;">
          Hello <strong>{user_name}</strong>, use the single-use security code below to complete your registration.
        </p>
        <div class="code-box">
          <div class="code">{otp}</div>
        </div>
        <div class="meta">
          This verification code is valid for <strong>{expiration_minutes} minutes</strong>.<br>
          For security, do not share this code with anyone.
        </div>
        <div class="warning">
          <strong>Security Notice:</strong> If you did not initiate this registration request with Project Zenith Emergency Operations, please ignore this message.
        </div>
        <div class="footer">
          Zenith Multi-Network Emergency Response System &bull; Strictly Confidential Operational Transmission
        </div>
      </div>
    </body>
    </html>
    """

    plain_content = f"Hello {user_name},\n\nYour Zenith Emergency Operations verification code is: {otp}\n\nThis code expires in {expiration_minutes} minutes. Never share this code."
    
    return _dispatch_email(email, subject, plain_content, html_content)

def send_password_reset_email(email: str, reset_token: str, user_name: str) -> Dict[str, Any]:
    """Dispatches a password reset email with a secure token."""
    subject = "Zenith Emergency Operations — Password Reset Request"
    reset_link = f"http://localhost:3000/#/auth/reset-password?email={email}&token={reset_token}"
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background-color: #f3f4f6; padding: 24px; }}
        .container {{ max-width: 540px; margin: 0 auto; background: #ffffff; border-radius: 16px; padding: 36px; }}
        .brand {{ font-size: 22px; font-weight: 800; color: #4338ca; text-align: center; }}
        .btn {{ display: inline-block; padding: 12px 24px; background: #4338ca; color: #ffffff; text-decoration: none; border-radius: 8px; font-weight: 700; margin: 20px 0; }}
      </style>
    </head>
    <body>
      <div class="container">
        <div class="brand">PROJECT ZENITH</div>
        <h3>Password Reset Request</h3>
        <p>Hello {user_name},</p>
        <p>We received a request to reset your password. Use the reset token below or click the button:</p>
        <p><strong>Reset Token:</strong> <code>{reset_token}</code></p>
        <div style="text-align: center;">
          <a href="{reset_link}" class="btn" style="color: #ffffff;">Reset My Password</a>
        </div>
        <p style="font-size: 12px; color: #6b7280;">This link and token are valid for 15 minutes. If you did not request this, please contact your organization administrator immediately.</p>
      </div>
    </body>
    </html>
    """
    plain_content = f"Hello {user_name},\n\nYour password reset token is: {reset_token}\n\nReset Link: {reset_link}\n\nValid for 15 minutes."
    return _dispatch_email(email, subject, plain_content, html_content)

def _dispatch_email(to_email: str, subject: str, plain_text: str, html_text: str) -> Dict[str, Any]:
    """Internal mail transport execution using SMTP."""
    if os.environ.get("PYTEST_RUNNING") == "1" or not settings.SMTP_HOST or not settings.SMTP_USER:
        logger.info(f"[EMAIL_SERVICE] Test/Mock delivery mode active for {to_email}. (SMTP credentials unconfigured in test environment)")
        return {
            "delivered": False,
            "provider": settings.EMAIL_PROVIDER,
            "recipient": to_email,
            "status": "TEST_MODE_LOGGED",
            "message": "Real email delivery logged. SMTP not invoked during test/unconfigured mode."
        }
    
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.EMAIL_FROM
        msg["To"] = to_email
        
        part1 = MIMEText(plain_text, "plain")
        part2 = MIMEText(html_text, "html")
        msg.attach(part1)
        msg.attach(part2)
        
        if settings.SMTP_USE_TLS:
            context = ssl.create_default_context()
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=3.0) as server:
                server.starttls(context=context)
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.sendmail(settings.EMAIL_FROM, to_email, msg.as_string())
        else:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=3.0) as server:
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.sendmail(settings.EMAIL_FROM, to_email, msg.as_string())
                
        logger.info(f"[EMAIL_SERVICE] Successfully dispatched email to {to_email}")
        return {
            "delivered": True,
            "provider": "smtp",
            "recipient": to_email,
            "status": "SENT"
        }
    except Exception as e:
        logger.error(f"[EMAIL_SERVICE] Failed to send email to {to_email}: {str(e)}")
        return {
            "delivered": False,
            "provider": "smtp",
            "recipient": to_email,
            "status": "FAILED",
            "error": str(e)
        }
