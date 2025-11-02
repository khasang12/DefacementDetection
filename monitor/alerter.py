import os
from dotenv import load_dotenv
from twilio.rest import Client as TwilioClient
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from logger import get_logger

logger = get_logger(__name__)

class Alerter:
    def __init__(self):
        load_dotenv()
        self.enable_sms = os.getenv('ENABLE_SMS', 'false').lower() == 'true'
        self.enable_email = os.getenv('ENABLE_EMAIL', 'false').lower() == 'true'

        self.twilio_client = None
        self.sendgrid_client = None

        if self.enable_sms:
            self.twilio_client = TwilioClient(os.getenv('TWILIO_ACCOUNT_SID'), os.getenv('TWILIO_AUTH_TOKEN'))

        if self.enable_email:
            self.sendgrid_client = SendGridAPIClient(os.getenv('SENDGRID_API_KEY'))

    def send_sms_alert(self, url: str, reason: str):
        message_body = f" Website: {url} | Reason: {reason}"
        try:
            message = self.twilio_client.messages.create(
                body=message_body,
                from_=os.getenv('TWILIO_FROM_NUMBER'),
                to=os.getenv('SMS_RECIPIENT')
            )
            logger.info(f"  -> Successfully sent SMS alert, SID: {message.sid}")
        except Exception as e:
            logger.error(f"  -> Error sending SMS: {e}")

    def send_email_alert(self, url: str, reason: str):
        message = Mail(
            from_email=os.getenv('SENDGRID_FROM_EMAIL'),
            to_emails=os.getenv('EMAIL_RECIPIENT'),
            subject=f" Defacement detected on {url}",
            html_content=(
                f"<strong>Defacement detected!</strong><br>"
                f"<p><strong>URL:</strong> {url}</p>"
                f"<p><strong>Details:</strong> {reason}</p>"
                "<p>Please check the system immediately.</p>"
            )
        )
        try:
            response = self.sendgrid_client.send(message)
            logger.info(f"  -> Successfully sent email alert, Status Code: {response.status_code}")
        except Exception as e:
            logger.error(f"  -> Error sending email: {e}")

    def alert(self, url: str, reason: str):
        logger.info(f"!!! DEFACEMENT DETECTED: {url} - {reason}!!!")
        if self.enable_sms and self.twilio_client:
            self.send_sms_alert(url, reason)
        if self.enable_email and self.sendgrid_client:
            self.send_email_alert(url, reason)