"""
Export module for Zendesk data.
Handles data transformation and CSV file generation.
"""

import csv
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Generator, Optional, List, Tuple, Dict

from config import ExportConfig, TicketFields, CommentFields
from zendesk_client import ZendeskClient
from state_manager import ExportState

logger = logging.getLogger(__name__)


def flatten_value(value: Any) -> str:
    """Convert complex values to string representation for CSV."""
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, bool):
        return str(value).lower()
    return str(value)


def extract_comments_from_ticket(ticket: dict) -> List[dict]:
    """Extract comment data embedded in ticket if available."""
    comments = []
    
    if "comment_ids" in ticket:
        return comments
    
    via = ticket.get("via", {})
    if via.get("channel") == "api" and "source" in via:
        pass
    
    return comments


class TicketExporter:
    """Exports tickets to CSV format with configurable fields."""
    
    def __init__(
        self,
        client: ZendeskClient,
        state: ExportState,
        output_dir: Optional[Path] = None
    ):
        self.client = client
        self.state = state
        self.output_dir = output_dir or ExportConfig.ensure_output_dir()
    
    def _generate_filename(self, prefix: str) -> Path:
        """Generate a timestamped filename."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return self.output_dir / f"{prefix}_{timestamp}.csv"
    
    def _get_ticket_row(self, ticket: dict, fields: List[str]) -> Dict[str, str]:
        """Extract and flatten ticket data for CSV row."""
        row = {}
        for field in fields:
            value = ticket.get(field)
            row[field] = flatten_value(value)
        return row
    
    def export_tickets(
        self,
        start_time: Optional[int] = None,
        use_saved_cursor: bool = True,
        include_comments: bool = True
    ) -> Tuple[Path, int]:
        """
        Export tickets to CSV.
        
        Args:
            start_time: Unix timestamp to start from (for new exports)
            use_saved_cursor: Whether to resume from saved cursor
            include_comments: Whether to fetch and include comments
        
        Returns:
            tuple: (output_file_path, number_of_tickets_exported)
        """
        cursor = self.state.tickets_cursor if use_saved_cursor else None
        
        if not cursor and not start_time:
            raise ValueError(
                "No saved cursor found. Please provide a start_time for initial export."
            )
        
        fields = TicketFields.get_enabled_fields()
        if include_comments:
            fields = fields + ["comments"]
        
        output_file = self._generate_filename("tickets")
        tickets_count = 0
        final_cursor = None
        
        logger.info(f"Starting ticket export to {output_file}")
        logger.info(f"Using {'saved cursor' if cursor else f'start_time={start_time}'}")
        
        result = self.client.incremental_tickets_cursor(
            start_time=start_time,
            cursor=cursor
        )
        
        with open(output_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            
            for ticket in result.items:
                row = self._get_ticket_row(ticket, fields)
                
                if include_comments:
                    try:
                        comments = self.client.get_ticket_comments(ticket["id"])
                        row["comments"] = flatten_value(comments)
                    except Exception as e:
                        logger.warning(f"Failed to fetch comments for ticket {ticket['id']}: {e}")
                        row["comments"] = ""
                
                writer.writerow(row)
                tickets_count += 1
                
                if tickets_count % 100 == 0:
                    logger.info(f"Exported {tickets_count} tickets...")
        
        final_cursor = result.cursor or cursor
        
        self.state.update_tickets_export(
            cursor=final_cursor,
            tickets_count=tickets_count,
            export_file=str(output_file)
        )
        
        logger.info(f"Export complete: {tickets_count} tickets saved to {output_file}")
        return output_file, tickets_count
    
    def export_tickets_without_comments(
        self,
        start_time: Optional[int] = None,
        use_saved_cursor: bool = True
    ) -> Tuple[Path, int]:
        """Export tickets without fetching comments (faster)."""
        return self.export_tickets(
            start_time=start_time,
            use_saved_cursor=use_saved_cursor,
            include_comments=False
        )


class EventExporter:
    """Exports ticket events to CSV format."""
    
    def __init__(
        self,
        client: ZendeskClient,
        state: ExportState,
        output_dir: Optional[Path] = None
    ):
        self.client = client
        self.state = state
        self.output_dir = output_dir or ExportConfig.ensure_output_dir()
    
    def _generate_filename(self, prefix: str) -> Path:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return self.output_dir / f"{prefix}_{timestamp}.csv"
    
    def export_events(
        self,
        start_time: Optional[int] = None,
        use_saved_end_time: bool = True,
        include_comments: bool = True
    ) -> Tuple[Path, int]:
        """
        Export ticket events to CSV.
        
        Args:
            start_time: Unix timestamp to start from
            use_saved_end_time: Whether to resume from saved end_time
            include_comments: Whether to sideload comment events
        
        Returns:
            tuple: (output_file_path, number_of_events_exported)
        """
        effective_start = self.state.events_end_time if use_saved_end_time else None
        effective_start = effective_start or start_time
        
        if not effective_start:
            raise ValueError(
                "No saved end_time found. Please provide a start_time for initial export."
            )
        
        event_fields = [
            "id", "ticket_id", "timestamp", "created_at", "updater_id",
            "via", "system", "child_events", "event_type"
        ]
        
        output_file = self._generate_filename("ticket_events")
        events_count = 0
        final_end_time = None
        
        logger.info(f"Starting events export to {output_file}")
        
        result = self.client.incremental_ticket_events(
            start_time=effective_start,
            include_comments=include_comments
        )
        
        with open(output_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=event_fields, extrasaction="ignore")
            writer.writeheader()
            
            for event in result.items:
                row = {field: flatten_value(event.get(field)) for field in event_fields}
                writer.writerow(row)
                events_count += 1
                
                if events_count % 100 == 0:
                    logger.info(f"Exported {events_count} events...")
        
        final_end_time = result.end_time
        
        self.state.update_events_export(
            end_time=final_end_time,
            events_count=events_count,
            export_file=str(output_file)
        )
        
        logger.info(f"Export complete: {events_count} events saved to {output_file}")
        return output_file, events_count


class CommentExporter:
    """Exports ticket comments to a separate CSV file."""
    
    def __init__(
        self,
        client: ZendeskClient,
        output_dir: Optional[Path] = None
    ):
        self.client = client
        self.output_dir = output_dir or ExportConfig.ensure_output_dir()
    
    def export_comments_for_tickets(
        self,
        ticket_ids: List[int],
        output_file: Optional[Path] = None
    ) -> Tuple[Path, int]:
        """
        Export comments for a list of ticket IDs.
        
        Args:
            ticket_ids: List of ticket IDs to fetch comments for
            output_file: Optional custom output path
        
        Returns:
            tuple: (output_file_path, number_of_comments_exported)
        """
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = self.output_dir / f"comments_{timestamp}.csv"
        
        fields = ["ticket_id"] + CommentFields.get_enabled_fields()
        comments_count = 0
        
        logger.info(f"Exporting comments for {len(ticket_ids)} tickets")
        
        with open(output_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            
            for i, ticket_id in enumerate(ticket_ids, 1):
                try:
                    comments = self.client.get_ticket_comments(ticket_id)
                    
                    for comment in comments:
                        row = {"ticket_id": ticket_id}
                        for field in CommentFields.get_enabled_fields():
                            row[field] = flatten_value(comment.get(field))
                        writer.writerow(row)
                        comments_count += 1
                    
                    if i % 50 == 0:
                        logger.info(f"Processed {i}/{len(ticket_ids)} tickets...")
                        
                except Exception as e:
                    logger.warning(f"Failed to fetch comments for ticket {ticket_id}: {e}")
        
        logger.info(f"Export complete: {comments_count} comments saved to {output_file}")
        return output_file, comments_count
