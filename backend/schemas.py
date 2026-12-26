from pydantic import BaseModel, EmailStr, Field
from typing import Optional


class UserLogin(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str
    email: EmailStr
    full_name: Optional[str] = None
    password: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None


class PasswordChange(BaseModel):
    old_password: str = Field(min_length=1)
    new_password: str = Field(min_length=6)


class RefreshRequest(BaseModel):
    refresh_token: str


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    stream: bool = True
    chat_mode: str = "free"
    selected_document_ids: Optional[list[int]] = None
    selected_category_id: Optional[int] = None


class DocumentCategoryCreate(BaseModel):
    name: str


class DocumentCategoryUpdate(BaseModel):
    name: str


class ClearHistoryRequest(BaseModel):
    session_id: Optional[str] = None


class AIConfigUpdate(BaseModel):
    model: str = Field(default="", max_length=200)
    base_url: Optional[str] = Field(default=None, max_length=500)
    api_key: Optional[str] = Field(default=None, max_length=500)
    embedding_model: Optional[str] = Field(default=None, max_length=200)
    embedding_base_url: Optional[str] = Field(default=None, max_length=500)
    embedding_api_key: Optional[str] = Field(default=None, max_length=500)
    embedding_dimension: Optional[int] = Field(default=None, ge=1, le=65536)
    reset_defaults: bool = False


class AIConfigResponse(BaseModel):
    model: str
    base_url: Optional[str] = None
    has_api_key: bool  # don't expose the key itself, just whether it's set
    embedding_model: str
    embedding_base_url: str
    has_embedding_api_key: bool
    embedding_dimension: Optional[int] = None
    chat_configured: bool
    embedding_configured: bool
    defaults: dict
