from pydantic import BaseModel, Field, field_validator

from app.modules.auth.permissions import Role


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("username")
    @classmethod
    def normalize(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not normalized:
            raise ValueError("Username cannot be blank")
        return normalized


class CreateUser(Login):
    password: str = Field(min_length=12, max_length=256)
    role: Role


class UpdateUser(BaseModel):
    role: Role
    active: bool
    password: str | None = Field(default=None, min_length=12, max_length=256)
