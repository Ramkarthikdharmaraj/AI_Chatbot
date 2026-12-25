import re
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


PASSWORD_PATTERN = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*[0-9])(?=.*[^A-Za-z0-9\s]).{12,128}$")
DISPLAY_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9 _'-]{1,59}$")
CONTROL_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class RegisterRequest(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=2, max_length=60)
    password: str = Field(min_length=12, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("display_name")
    @classmethod
    def name_pattern(cls, value: str) -> str:
        value = value.strip()
        if not DISPLAY_PATTERN.fullmatch(value):
            raise ValueError("Name must start with a letter and use letters, numbers, spaces, apostrophes, or hyphens")
        return value

    @field_validator("password")
    @classmethod
    def password_pattern(cls, value: str) -> str:
        if not PASSWORD_PATTERN.fullmatch(value):
            raise ValueError("Password needs 12+ characters with upper, lower, number, and symbol")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: EmailStr
    display_name: str
    created_at: datetime


class Source(BaseModel):
    document_id: str
    filename: str
    page_number: int | None
    section: str
    chunk_id: int
    excerpt: str = ""


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    session_id: UUID | None = None

    @field_validator("question")
    @classmethod
    def clean_question(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2 or CONTROL_PATTERN.search(value):
            raise ValueError("Enter a valid question of at least two characters")
        return value


class AskResponse(BaseModel):
    answer: str
    found_in_documents: bool
    sources: list[Source]
    session_id: str


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    filename: str
    file_type: str
    processing_status: str


class SessionSummary(BaseModel):
    id: str
    title: str
    created_at: datetime
    message_count: int
    view_only: bool = False
    owner_name: str | None = None


class RenameSessionRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value or CONTROL_PATTERN.search(value):
            raise ValueError("Enter a valid conversation title")
        return value


class ShareSessionRequest(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return value.lower()


class SharedUser(BaseModel):
    id: str
    email: EmailStr
    display_name: str


class MessageResponse(BaseModel):
    role: str
    content: str
    created_at: datetime
    sources: list[Source] = Field(default_factory=list)


class AnalyticsDocument(DocumentResponse):
    uploaded_at: datetime
    chunk_count: int
    page_count: int
    section_count: int


class AnalyticsResponse(BaseModel):
    summary: dict[str, int]
    file_types: list[dict[str, str | int]]
    uploads: list[dict[str, str | int]]
    documents: list[AnalyticsDocument]
    graph: dict[str, list[dict]]

