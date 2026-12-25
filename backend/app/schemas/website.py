"""Website integration and public widget contracts."""

import re
from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from .api import AskRequest, Source


def normalize_origin(value: str) -> str:
    parsed = urlsplit(value.strip())
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password
            or parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
        raise ValueError("Use an exact website origin such as https://example.com")
    if parsed.scheme != "https" and parsed.hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("Public website origins must use HTTPS")
    port = f":{parsed.port}" if parsed.port and parsed.port != (443 if parsed.scheme == "https" else 80) else ""
    return f"{parsed.scheme}://{parsed.hostname.lower()}{port}"


class WebsiteConfigInput(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    logo_url: str | None = Field(default=None, max_length=500)
    primary_color: str = "#35b88b"
    welcome_message: str = Field(default="Hello! Ask me about this website's documents.", min_length=2, max_length=500)
    position: Literal["bottom-right", "bottom-left"] = "bottom-right"
    allowed_origins: list[str] = Field(min_length=1, max_length=10)
    document_access_mode: Literal["selected", "all_owner"] = "selected"
    active: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = re.sub(r"[^\w\s&'-]", " ", value, flags=re.UNICODE)
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Enter a chatbot name")
        return value[0].upper() + value[1:]

    @field_validator("primary_color")
    @classmethod
    def color(cls, value: str) -> str:
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
            raise ValueError("Color must be a six-digit hex value")
        return value.lower()

    @field_validator("logo_url")
    @classmethod
    def logo(cls, value: str | None) -> str | None:
        if not value:
            return None
        parsed = urlsplit(value)
        if parsed.scheme != "https" and not (parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1"}):
            raise ValueError("Logo URL must use HTTPS")
        if not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Enter a valid logo URL")
        return value

    @field_validator("allowed_origins")
    @classmethod
    def origins(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(normalize_origin(value) for value in values))


class WebsiteResponse(WebsiteConfigInput):
    id: str
    document_ids: list[str]
    accessible_document_count: int = 0
    created_at: datetime
    updated_at: datetime
    conversations: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


class WebsiteCreated(WebsiteResponse):
    api_key: str


class WebsiteDocumentsRequest(BaseModel):
    document_ids: list[UUID] = Field(max_length=100)


class WebsitePublicConfig(BaseModel):
    id: str
    name: str
    logo_url: str | None
    primary_color: str
    welcome_message: str
    position: Literal["bottom-right", "bottom-left"]


class WebsiteBootstrap(BaseModel):
    token: str
    website: WebsitePublicConfig


class WebsiteAskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    conversation_id: UUID | None = None

    @field_validator("question")
    @classmethod
    def clean_question(cls, value: str) -> str:
        return AskRequest.model_validate({"question": value}).question


class WebsiteAnswer(BaseModel):
    answer: str
    found_in_documents: bool
    sources: list[Source]
    conversation_id: str
    input_tokens: int
    output_tokens: int
    cache_hit: bool


class WebsiteConversationSummary(BaseModel):
    id: str
    created_at: datetime
    message_count: int
