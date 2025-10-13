import os
from dotenv import load_dotenv
from twilio.rest import Client as TwilioClient
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail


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
        message_body = f" Website: {url} | Lý do: {reason}"
        try:
            message = self.twilio_client.messages.create(
                body=message_body,
                from_=os.getenv('TWILIO_FROM_NUMBER'),
                to=os.getenv('SMS_RECIPIENT')
            )
            print(f"  -> Đã gửi cảnh báo SMS thành công, SID: {message.sid}")
        except Exception as e:
            print(f"  -> Lỗi khi gửi SMS: {e}")

    def send_email_alert(self, url: str, reason: str):
        message = Mail(
            from_email=os.getenv('SENDGRID_FROM_EMAIL'),
            to_emails=os.getenv('EMAIL_RECIPIENT'),
            subject=f" Phát hiện Defacement trên {url}",
            html_content=f"<strong>Phát hiện dấu hiệu tấn công defacement!</strong><br><p><strong>URL:</strong> {url}</p><p><strong>Chi tiết:</strong> {reason}</p><p>Vui lòng kiểm tra hệ thống ngay lập tức.</p>"
        )
        try:
            response = self.sendgrid_client.send(message)
            print(f"  -> Đã gửi cảnh báo Email thành công, Status Code: {response.status_code}")
        except Exception as e:
            print(f"  -> Lỗi khi gửi Email: {e}")

    def alert(self, url: str, reason: str):
        print(f"!!! PHÁT HIỆN DEFACEMENT: {url} - {reason}!!!")
        if self.enable_sms and self.twilio_client:
            self.send_sms_alert(url, reason)
        if self.enable_email and self.sendgrid_client:
            self.send_email_alert(url, reason)