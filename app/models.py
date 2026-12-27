"""Pydantic request and response models for YT Outreach Studio."""

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

LeadStatus = Literal[
    "Idea",
    "New",
    "Queued",
    "Sent",
    "Replied",
    "Bounced",
    "Do Not Contact",
]


class LeadCreate(BaseModel):
    """Payload for creating or manually adding a lead."""

    email: str
    creator_name: str = ""
    channel_id: str = ""
    channel_url: str = ""
    video_title: str = ""
    video_url: str = ""
    keyword: str = ""
    subscribers: int = 0
    video_views: int = 0
    published_at: str = ""
    language: str = ""
    status: LeadStatus = "New"
    tags: str = ""
    notes: str = ""
    custom_fields: Dict[str, Any] = Field(default_factory=dict)


class LeadUpdate(BaseModel):
    """Payload for updating an existing lead."""

    email: Optional[str] = None
    creator_name: Optional[str] = None
    channel_id: Optional[str] = None
    channel_url: Optional[str] = None
    video_title: Optional[str] = None
    video_url: Optional[str] = None
    keyword: Optional[str] = None
    subscribers: Optional[int] = None
    video_views: Optional[int] = None
    published_at: Optional[str] = None
    language: Optional[str] = None
    status: Optional[LeadStatus] = None
    tags: Optional[str] = None
    notes: Optional[str] = None
    custom_fields: Optional[Dict[str, Any]] = None


class BulkStatusRequest(BaseModel):
    """Update status for multiple selected leads at once."""

    lead_ids: List[int]
    status: LeadStatus


class BulkDeleteRequest(BaseModel):
    """Delete multiple selected leads."""

    lead_ids: List[int]


class ScrapeRequest(BaseModel):
    """Parameters for starting a YouTube keyword scrape job."""

    keywords: str = Field(..., min_length=1)
    engine: Literal["youtube_api", "yt_dlp"] = "youtube_api"
    max_results: int = Field(default=25, ge=1, le=100)
    min_subscribers: int = Field(default=0, ge=0)
    max_subscribers: int = Field(default=0, ge=0)
    min_views: int = Field(default=0, ge=0)
    published_within_days: int = Field(default=0, ge=0)
    language: str = ""
    default_status: LeadStatus = "New"


class TemplateCreate(BaseModel):
    """Payload for creating or updating an email template."""

    name: str = Field(..., min_length=1)
    subject: str = Field(..., min_length=1)
    html_body: str = Field(..., min_length=1)
    text_body: str = ""
    fallbacks: Dict[str, str] = Field(default_factory=dict)
    include_opt_out: bool = True


class TemplatePreviewRequest(BaseModel):
    """Payload for rendering a live template preview against a lead."""

    subject: str
    html_body: str
    text_body: str = ""
    fallbacks: Dict[str, str] = Field(default_factory=dict)
    include_opt_out: bool = True
    lead_id: Optional[int] = None


class CampaignCreate(BaseModel):
    """Payload for creating a new outreach campaign."""

    name: str = Field(..., min_length=1)
    template_id: int
    lead_ids: Optional[List[int]] = None
    status_filter: Optional[str] = "ALL_UNCONTACTED"
    min_delay_sec: int = Field(default=30, ge=0, le=600)
    max_delay_sec: int = Field(default=90, ge=0, le=900)
    daily_cap: int = Field(default=40, ge=1, le=500)


class CampaignStartRequest(BaseModel):
    """Runtime SMTP credentials supplied when starting/resuming a campaign."""

    smtp_password: str = Field(..., min_length=1)
    smtp_username: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_security: Optional[Literal["ssl", "starttls"]] = None
    lead_ids: Optional[List[int]] = None


class SettingsUpdate(BaseModel):
    """Partial update for application settings."""

    youtube_api_key: Optional[str] = None
    smtp_preset: Optional[Literal["gmail", "custom"]] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_security: Optional[Literal["ssl", "starttls"]] = None
    smtp_username: Optional[str] = None
    default_min_delay_sec: Optional[int] = Field(default=None, ge=0, le=600)
    default_max_delay_sec: Optional[int] = Field(default=None, ge=0, le=900)
    default_daily_cap: Optional[int] = Field(default=None, ge=1, le=500)
    custom_field_definitions: Optional[List[str]] = None
