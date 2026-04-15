"""
Zendesk API Client for Incremental Exports.
Handles authentication, rate limiting, and API requests.
"""

import time
import logging
from typing import Generator, Any, Optional, List, Callable
from dataclasses import dataclass
import requests
from requests.auth import HTTPBasicAuth

from config import ZendeskConfig, ExportConfig

logger = logging.getLogger(__name__)


@dataclass
class IncrementalResult:
    """Container for incremental export results with cursor/timestamp tracking."""
    items: List[dict]
    cursor: Optional[str] = None
    end_time: Optional[int] = None
    end_of_stream: bool = False


class RateLimiter:
    """Simple rate limiter for API requests."""
    
    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests: List[float] = []
    
    def wait_if_needed(self) -> None:
        """Wait if we've exceeded the rate limit."""
        now = time.time()
        self.requests = [t for t in self.requests if now - t < self.window_seconds]
        
        if len(self.requests) >= self.max_requests:
            sleep_time = self.window_seconds - (now - self.requests[0]) + 1
            logger.info(f"Rate limit reached, sleeping for {sleep_time:.1f} seconds")
            time.sleep(sleep_time)
        
        self.requests.append(time.time())


class ZendeskClient:
    """Client for Zendesk API with support for incremental exports."""
    
    def __init__(self):
        ZendeskConfig.validate()
        self.base_url = ZendeskConfig.base_url()
        self.auth = HTTPBasicAuth(
            f"{ZendeskConfig.EMAIL}/token",
            ZendeskConfig.API_TOKEN
        )
        self.session = requests.Session()
        self.session.auth = self.auth
        self.session.headers.update({"Content-Type": "application/json"})
        self.rate_limiter = RateLimiter(
            ExportConfig.RATE_LIMIT_REQUESTS,
            ExportConfig.RATE_LIMIT_WINDOW
        )
    
    def _request(self, method: str, endpoint: str, **kwargs) -> requests.Response:
        """Make an API request with rate limiting and error handling."""
        self.rate_limiter.wait_if_needed()
        
        url = f"{self.base_url}/{endpoint}" if not endpoint.startswith("http") else endpoint
        
        response = self.session.request(method, url, **kwargs)
        
        if response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", 60))
            logger.warning(f"Rate limited by API, retrying after {retry_after} seconds")
            time.sleep(retry_after)
            return self._request(method, endpoint, **kwargs)
        
        response.raise_for_status()
        return response
    
    def get(self, endpoint: str, params: Optional[dict] = None) -> dict:
        """Make a GET request."""
        response = self._request("GET", endpoint, params=params)
        return response.json()
    
    def incremental_tickets_cursor(
        self,
        start_time: Optional[int] = None,
        cursor: Optional[str] = None,
        per_page: int = 1000,
        callback: Optional[Callable[[dict], None]] = None
    ) -> IncrementalResult:
        """
        Fetch tickets using cursor-based incremental export.
        
        Args:
            start_time: Unix timestamp for initial export (required if no cursor)
            cursor: Cursor from previous export (takes precedence over start_time)
            per_page: Number of results per page (max 1000)
            callback: Optional function to call for each ticket (for streaming processing)
        
        Returns:
            IncrementalResult: Contains tickets list, final cursor, and stream status
        """
        if cursor:
            params = {"cursor": cursor}
        elif start_time:
            params = {"start_time": start_time, "per_page": per_page}
        else:
            raise ValueError("Either start_time or cursor must be provided")
        
        all_tickets = []
        final_cursor = None
        page_count = 0
        end_of_stream = False
        
        while True:
            page_count += 1
            logger.info(f"Fetching tickets page {page_count}...")
            
            data = self.get("incremental/tickets/cursor", params)
            tickets = data.get("tickets", [])
            
            logger.info(f"Retrieved {len(tickets)} tickets")
            
            for ticket in tickets:
                if callback:
                    callback(ticket)
                all_tickets.append(ticket)
            
            final_cursor = data.get("after_cursor")
            end_of_stream = data.get("end_of_stream", False)
            
            if end_of_stream:
                logger.info("Reached end of ticket stream")
                break
            
            if not data.get("after_url"):
                break
            
            params = {"cursor": final_cursor}
        
        return IncrementalResult(
            items=all_tickets,
            cursor=final_cursor,
            end_of_stream=end_of_stream
        )
    
    def incremental_ticket_events(
        self,
        start_time: int,
        include_comments: bool = True,
        callback: Optional[Callable[[dict], None]] = None
    ) -> IncrementalResult:
        """
        Fetch ticket events using time-based incremental export.
        
        Args:
            start_time: Unix timestamp to start from
            include_comments: Whether to sideload comment events
            callback: Optional function to call for each event
        
        Returns:
            IncrementalResult: Contains events list, end_time, and stream status
        """
        params = {"start_time": start_time}
        if include_comments:
            params["include"] = "comment_events"
        
        all_events = []
        end_time = None
        page_count = 0
        end_of_stream = False
        
        while True:
            page_count += 1
            logger.info(f"Fetching ticket events page {page_count}...")
            
            data = self.get("incremental/ticket_events", params)
            events = data.get("ticket_events", [])
            
            logger.info(f"Retrieved {len(events)} events")
            
            for event in events:
                if callback:
                    callback(event)
                all_events.append(event)
            
            end_time = data.get("end_time")
            end_of_stream = data.get("end_of_stream", False)
            
            if end_of_stream:
                logger.info("Reached end of events stream")
                break
            
            next_page = data.get("next_page")
            if not next_page:
                break
            
            params = {"start_time": end_time}
            if include_comments:
                params["include"] = "comment_events"
        
        return IncrementalResult(
            items=all_events,
            end_time=end_time,
            end_of_stream=end_of_stream
        )
    
    def get_ticket_comments(self, ticket_id: int) -> List[dict]:
        """Fetch all comments for a specific ticket."""
        comments = []
        endpoint = f"tickets/{ticket_id}/comments"
        
        while endpoint:
            data = self.get(endpoint)
            comments.extend(data.get("comments", []))
            endpoint = data.get("next_page")
        
        return comments
