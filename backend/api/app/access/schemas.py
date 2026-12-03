import re
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, StrictBool, StringConstraints, field_validator

Password = Annotated[str, StringConstraints(min_length=12, max_length=128)]


class EmailInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().casefold()
        if len(value) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("E-mail inválido")
        return value


class Credentials(EmailInput):
    password: Password


class ResetToken(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class NewPassword(ResetToken):
    password: Password


class AccountView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: str
    reminders_enabled: bool


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reminders_enabled: StrictBool
