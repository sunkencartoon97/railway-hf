from flask_mail import Mail, Message
from flask import render_template
import os
import io
from xhtml2pdf import pisa

mail = Mail()

def init_mail(app):
    """Configures Flask-Mail with Gmail settings."""
    app.config['MAIL_SERVER'] = 'smtp.gmail.com'
    app.config['MAIL_PORT'] = 465
    app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME')
    app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD')
    app.config['MAIL_USE_TLS'] = False
    app.config['MAIL_USE_SSL'] = True
    mail.init_app(app)

def generate_pdf_bytes(html_content):
    """Converts HTML to PDF bytes in memory."""
    pdf_buffer = io.BytesIO()
    pisa_status = pisa.CreatePDF(io.BytesIO(html_content.encode('utf-8')), dest=pdf_buffer)
    if pisa_status.err:
        return None
    return pdf_buffer.getvalue()

def send_reset_email(to_email, token):
    """Sends the password reset code."""
    try:
        msg = Message("Password Reset Request", sender=os.getenv('MAIL_USERNAME'), recipients=[to_email])
        msg.body = f"Your RailConnect Secure Reset Code is: {token}\n\nThis code expires in 15 minutes."
        mail.send(msg)
        print(f"📧 Email sent to {to_email}")
        return True
    except Exception as e:
        print(f"❌ Email Error: {e}")
        return False

def send_ticket_email(to_email, pnr, html_content):
    """Generates PDF from HTML and emails it."""
    try:
        pdf_bytes = generate_pdf_bytes(html_content)
        if not pdf_bytes:
            print("❌ Failed to generate PDF for email")
            return False

        msg = Message(f"Your Ticket: {pnr}", sender=os.getenv('MAIL_USERNAME'), recipients=[to_email])
        msg.body = "Thank you for booking with RailConnect. Please find your official e-Ticket attached."
        msg.attach(f"Ticket_{pnr}.pdf", "application/pdf", pdf_bytes)
        
        mail.send(msg)
        print(f"📧 Ticket sent to {to_email}")
        return True
    except Exception as e:
        print(f"❌ Email Error: {e}")
        return False