"""
Configuration module for Zendesk Incremental Exports.
Loads settings from environment variables and provides field configurations.
"""

import os
from pathlib import Path
from typing import List, Dict
from dotenv import load_dotenv

load_dotenv()


class ZendeskConfig:
    """Zendesk API configuration."""
    
    SUBDOMAIN: str = os.getenv("ZENDESK_SUBDOMAIN", "")
    EMAIL: str = os.getenv("ZENDESK_EMAIL", "")
    API_TOKEN: str = os.getenv("ZENDESK_API_TOKEN", "")
    
    @classmethod
    def base_url(cls) -> str:
        return f"https://{cls.SUBDOMAIN}.zendesk.com/api/v2"
    
    @classmethod
    def validate(cls) -> bool:
        """Validate that all required credentials are set."""
        if not all([cls.SUBDOMAIN, cls.EMAIL, cls.API_TOKEN]):
            raise ValueError(
                "Missing Zendesk credentials. "
                "Please set ZENDESK_SUBDOMAIN, ZENDESK_EMAIL, and ZENDESK_API_TOKEN "
                "in your .env file."
            )
        return True


class ExportConfig:
    """Export settings and paths."""
    
    BASE_DIR: Path = Path(__file__).parent
    OUTPUT_DIR: Path = BASE_DIR / "exports"
    STATE_FILE: Path = BASE_DIR / "export_state.json"
    
    PER_PAGE: int = 1000
    RATE_LIMIT_REQUESTS: int = 10
    RATE_LIMIT_WINDOW: int = 60
    
    @classmethod
    def ensure_output_dir(cls) -> Path:
        """Create output directory if it doesn't exist."""
        cls.OUTPUT_DIR.mkdir(exist_ok=True)
        return cls.OUTPUT_DIR


class TicketFields:
    """
    Configurable ticket fields for export.
    Set to True to include, False to exclude.
    """
    
    FIELD_CONFIG = {
        "id": True,
        "url": True,
        "external_id": True,
        "created_at": True,
        "updated_at": True,
        "type": True,
        "subject": True,
        "raw_subject": True,
        "description": True,
        "priority": True,
        "status": True,
        "recipient": True,
        "requester_id": True,
        "submitter_id": True,
        "assignee_id": True,
        "organization_id": True,
        "group_id": True,
        "collaborator_ids": True,
        "follower_ids": True,
        "email_cc_ids": True,
        "forum_topic_id": True,
        "problem_id": True,
        "has_incidents": True,
        "is_public": True,
        "due_at": True,
        "tags": True,
        "custom_fields": True,
        "satisfaction_rating": True,
        "sharing_agreement_ids": True,
        "brand_id": True,
        "allow_channelback": True,
        "allow_attachments": True,
        "from_messaging_channel": True,
        "via": True,
        "generated_timestamp": True,
    }
    
    @classmethod
    def get_enabled_fields(cls) -> List[str]:
        """Return list of fields that are enabled for export."""
        return [field for field, enabled in cls.FIELD_CONFIG.items() if enabled]
    
    @classmethod
    def set_field(cls, field_name: str, enabled: bool) -> None:
        """Enable or disable a specific field."""
        if field_name in cls.FIELD_CONFIG:
            cls.FIELD_CONFIG[field_name] = enabled
    
    @classmethod
    def set_fields(cls, fields: Dict[str, bool]) -> None:
        """Update multiple field settings at once."""
        for field, enabled in fields.items():
            cls.set_field(field, enabled)


class CommentFields:
    """Configurable comment fields for export."""
    
    FIELD_CONFIG = {
        "id": True,
        "type": True,
        "author_id": True,
        "body": True,
        "html_body": True,
        "plain_body": True,
        "public": True,
        "attachments": True,
        "audit_id": True,
        "via": True,
        "created_at": True,
    }
    
    @classmethod
    def get_enabled_fields(cls) -> List[str]:
        return [field for field, enabled in cls.FIELD_CONFIG.items() if enabled]
