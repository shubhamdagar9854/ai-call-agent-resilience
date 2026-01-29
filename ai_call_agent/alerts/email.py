import smtplib
from email.mime.text import MIMEText
from typing import List

class EmailAlert:
    def __init__(self, smtp_server: str, smtp_port: int, sender: str, password: str, recipients: List[str]):
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.sender = sender
        self.password = password
        self.recipients = recipients

    def send(self, subject: str, message: str):
        msg = MIMEText(message)
        msg['Subject'] = subject
        msg['From'] = self.sender
        msg['To'] = ", ".join(self.recipients)

        with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
            server.starttls()
            server.login(self.sender, self.password)
            server.send_message(msg)
