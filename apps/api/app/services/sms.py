from abc import ABC, abstractmethod


class SMSProvider(ABC):
    @abstractmethod
    def send_otp(self, phone: str, code: str) -> None:
        raise NotImplementedError


class ConsoleSMSProvider(SMSProvider):
    def send_otp(self, phone: str, code: str) -> None:
        # Deliberately do not log OTPs. Development delivery is a no-op.
        return


def get_sms_provider() -> SMSProvider:
    return ConsoleSMSProvider()
