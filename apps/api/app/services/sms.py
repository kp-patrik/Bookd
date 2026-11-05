from abc import ABC, abstractmethod

import httpx

from app.core.config import get_settings


class SMSProvider(ABC):
    @abstractmethod
    def send_otp(self, phone: str, code: str) -> None:
        raise NotImplementedError


class ConsoleSMSProvider(SMSProvider):
    def send_otp(self, phone: str, code: str) -> None:
        # Deliberately do not log OTPs. Development delivery is a no-op.
        return


class TwilioSMSProvider(SMSProvider):
    def __init__(self, account_sid: str, auth_token: str, from_number: str):
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_number = from_number

    def send_otp(self, phone: str, code: str) -> None:
        response = httpx.post(
            f'https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json',
            data={'To': phone, 'From': self.from_number, 'Body': f'Your Bookd verification code is {code}.'},
            auth=(self.account_sid, self.auth_token),
            timeout=5,
        )
        response.raise_for_status()


def get_sms_provider() -> SMSProvider:
    settings = get_settings()
    if settings.otp_provider == 'console':
        return ConsoleSMSProvider()
    if settings.sms_account_sid and settings.sms_auth_token and settings.sms_from_number:
        return TwilioSMSProvider(settings.sms_account_sid, settings.sms_auth_token, settings.sms_from_number)
    raise RuntimeError('SMS provider credentials are not configured')
