
import os
import requests
import smtplib

from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

NTFY_TOPIC = os.getenv("NTFY_TOPIC")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")


def send_ntfy(message):
    if not NTFY_TOPIC:
        print("ntfy topic is missing")
        return

    url = f"https://ntfy.sh/{NTFY_TOPIC}"
    response = requests.post(url, data=message.encode("utf-8"), timeout=15)
    response.raise_for_status()
    print("ntfy notification sent")


def send_telegram(message):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram credentials are missing")
        return

    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"

    response = requests.post(
        url,
        data={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message
        },
        timeout=15
    )

    response.raise_for_status()
    print("Telegram notification sent")


def send_email(message):
    if not all([GMAIL_ADDRESS, GMAIL_APP_PASSWORD]):
        print("Gmail credentials are missing")
        return

    email = EmailMessage()
    email["Subject"] = "AVENGERS: DOOMSDAY Ticket Alert"
    email["From"] = GMAIL_ADDRESS
    email["To"] = GMAIL_ADDRESS
    email.set_content(message)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as server:
        server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        server.send_message(email)

    print("Email notification sent")


if __name__ == "__main__":
    test_message = (
        "AVENGERS: DOOMSDAY\n\n"
        "Notification system test successful!\n"
        "Your movie ticket alert project is connected."
    )

    for channel, function in [
        ("ntfy", send_ntfy),
        ("Telegram", send_telegram),
        ("Gmail", send_email)
    ]:
        try:
            print(f"\nTesting {channel}...")
            function(test_message)
        except Exception as error:
            print(f"{channel} failed: {error}")
