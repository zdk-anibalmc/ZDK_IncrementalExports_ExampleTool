"""
State Manager for tracking incremental export progress.
Persists cursors and timestamps to enable resumable exports.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Optional, Dict

from config import ExportConfig

logger = logging.getLogger(__name__)


class ExportState:
    """Manages export state persistence for incremental exports."""
    
    def __init__(self, state_file: Optional[Path] = None):
        self.state_file = state_file or ExportConfig.STATE_FILE
        self._state: Dict[str, Any] = self._load_state()
    
    def _load_state(self) -> Dict[str, Any]:
        """Load state from file or return empty state."""
        if self.state_file.exists():
            try:
                with open(self.state_file, "r", encoding="utf-8") as f:
                    state = json.load(f)
                    logger.info(f"Loaded existing state from {self.state_file}")
                    return state
            except (json.JSONDecodeError, IOError) as e:
                logger.warning(f"Failed to load state file: {e}. Starting fresh.")
        
        return {
            "tickets": {
                "cursor": None,
                "last_export": None,
                "total_exported": 0
            },
            "ticket_events": {
                "end_time": None,
                "last_export": None,
                "total_exported": 0
            },
            "exports_history": []
        }
    
    def _save_state(self) -> None:
        """Persist state to file."""
        with open(self.state_file, "w", encoding="utf-8") as f:
            json.dump(self._state, f, indent=2, default=str)
        logger.debug(f"State saved to {self.state_file}")
    
    @property
    def tickets_cursor(self) -> Optional[str]:
        """Get the cursor for ticket exports."""
        return self._state["tickets"].get("cursor")
    
    @tickets_cursor.setter
    def tickets_cursor(self, cursor: Optional[str]) -> None:
        """Set the cursor for ticket exports."""
        self._state["tickets"]["cursor"] = cursor
        self._save_state()
    
    @property
    def events_end_time(self) -> Optional[int]:
        """Get the end_time for event exports."""
        return self._state["ticket_events"].get("end_time")
    
    @events_end_time.setter
    def events_end_time(self, end_time: Optional[int]) -> None:
        """Set the end_time for event exports."""
        self._state["ticket_events"]["end_time"] = end_time
        self._save_state()
    
    def update_tickets_export(
        self,
        cursor: Optional[str],
        tickets_count: int,
        export_file: Optional[str] = None
    ) -> None:
        """Update state after a tickets export."""
        now = datetime.now().isoformat()
        self._state["tickets"]["cursor"] = cursor
        self._state["tickets"]["last_export"] = now
        self._state["tickets"]["total_exported"] += tickets_count
        
        self._state["exports_history"].append({
            "type": "tickets",
            "timestamp": now,
            "count": tickets_count,
            "file": export_file,
            "cursor": cursor
        })
        
        self._save_state()
        logger.info(f"Updated tickets state: {tickets_count} tickets exported")
    
    def update_events_export(
        self,
        end_time: Optional[int],
        events_count: int,
        export_file: Optional[str] = None
    ) -> None:
        """Update state after an events export."""
        now = datetime.now().isoformat()
        self._state["ticket_events"]["end_time"] = end_time
        self._state["ticket_events"]["last_export"] = now
        self._state["ticket_events"]["total_exported"] += events_count
        
        self._state["exports_history"].append({
            "type": "ticket_events",
            "timestamp": now,
            "count": events_count,
            "file": export_file,
            "end_time": end_time
        })
        
        self._save_state()
        logger.info(f"Updated events state: {events_count} events exported")
    
    def get_summary(self) -> Dict[str, Any]:
        """Get a summary of the current export state."""
        return {
            "tickets": {
                "has_cursor": self.tickets_cursor is not None,
                "last_export": self._state["tickets"].get("last_export"),
                "total_exported": self._state["tickets"].get("total_exported", 0)
            },
            "ticket_events": {
                "has_end_time": self.events_end_time is not None,
                "last_export": self._state["ticket_events"].get("last_export"),
                "total_exported": self._state["ticket_events"].get("total_exported", 0)
            },
            "recent_exports": self._state["exports_history"][-5:]
        }
    
    def reset(self, export_type: Optional[str] = None) -> None:
        """
        Reset export state.
        
        Args:
            export_type: "tickets", "events", or None for both
        """
        if export_type in (None, "tickets"):
            self._state["tickets"] = {
                "cursor": None,
                "last_export": None,
                "total_exported": 0
            }
            logger.info("Reset tickets export state")
        
        if export_type in (None, "events"):
            self._state["ticket_events"] = {
                "end_time": None,
                "last_export": None,
                "total_exported": 0
            }
            logger.info("Reset events export state")
        
        self._save_state()
