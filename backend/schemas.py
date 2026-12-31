from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field, validator


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: Optional[str] = None
    document_ids: list[str] = Field(default_factory=list, max_items=20)

    @validator("message")
    def validate_message(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Message cannot be empty or whitespace.")

        return value


class ChatResponse(BaseModel):
    conversation_id: str
    message: str
    model: str


class RegistrationRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: str
    email: EmailStr


class AuthResponse(BaseModel):
    user: UserResponse


class AgentGoalRequest(BaseModel):
    goal: str = Field(min_length=3, max_length=2000)


class AgentStep(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    instruction: str = Field(min_length=3, max_length=1200)
    tool: Literal["reason", "calculate", "utc_time"]
    status: Literal["pending", "running", "completed", "failed"] = "pending"
    result: Optional[str] = None