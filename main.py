#!/usr/bin/env python3
"""
Zendesk Incremental Export Tool

An example CLI tool for performing incremental exports of Zendesk tickets, events, and comments.
Supports cursor-based pagination and state persistence for resumable exports.

Usage:
    python main.py tickets --start-time 1704067200
    python main.py tickets --continue
    python main.py events --start-time 1704067200
    python main.py status
    python main.py reset --type tickets
"""

import argparse
import logging
import sys
from datetime import datetime, timedelta

from config import ZendeskConfig, ExportConfig, TicketFields
from zendesk_client import ZendeskClient
from state_manager import ExportState
from exporter import TicketExporter, EventExporter


def setup_logging(verbose: bool = False) -> None:
    """Configure logging for the application."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )


def parse_date(date_str: str) -> int:
    """Parse date string to Unix timestamp."""
    formats = [
        "%Y-%m-%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d",
        "%d-%m-%Y",
    ]
    
    for fmt in formats:
        try:
            dt = datetime.strptime(date_str, fmt)
            return int(dt.timestamp())
        except ValueError:
            continue
    
    try:
        return int(date_str)
    except ValueError:
        raise ValueError(
            f"Invalid date format: {date_str}. "
            f"Use YYYY-MM-DD or Unix timestamp."
        )


def cmd_export_tickets(args: argparse.Namespace) -> int:
    """Export tickets command handler."""
    client = ZendeskClient()
    state = ExportState()
    exporter = TicketExporter(client, state)
    
    start_time = None
    use_saved_cursor = args.use_continue
    
    if args.start_time:
        start_time = parse_date(args.start_time)
        use_saved_cursor = False
    elif args.days_ago:
        start_time = int((datetime.now() - timedelta(days=args.days_ago)).timestamp())
        use_saved_cursor = False
    
    if use_saved_cursor and not state.tickets_cursor:
        logging.error(
            "No saved cursor found. Please provide --start-time or --days-ago "
            "for initial export."
        )
        return 1
    
    try:
        output_file, count = exporter.export_tickets(
            start_time=start_time,
            use_saved_cursor=use_saved_cursor,
            include_comments=args.include_comments
        )
        
        print(f"\nExport completed successfully!")
        print(f"  - Tickets exported: {count}")
        print(f"  - Output file: {output_file}")
        print(f"\nRun 'python main.py tickets --continue' for future incremental exports.")
        return 0
        
    except Exception as e:
        logging.error(f"Export failed: {e}")
        return 1


def cmd_export_events(args: argparse.Namespace) -> int:
    """Export ticket events command handler."""
    client = ZendeskClient()
    state = ExportState()
    exporter = EventExporter(client, state)
    
    start_time = None
    use_saved = args.use_continue
    
    if args.start_time:
        start_time = parse_date(args.start_time)
        use_saved = False
    elif args.days_ago:
        start_time = int((datetime.now() - timedelta(days=args.days_ago)).timestamp())
        use_saved = False
    
    if use_saved and not state.events_end_time:
        logging.error(
            "No saved end_time found. Please provide --start-time or --days-ago "
            "for initial export."
        )
        return 1
    
    try:
        output_file, count = exporter.export_events(
            start_time=start_time,
            use_saved_end_time=use_saved,
            include_comments=args.include_comments
        )
        
        print(f"\nExport completed successfully!")
        print(f"  - Events exported: {count}")
        print(f"  - Output file: {output_file}")
        return 0
        
    except Exception as e:
        logging.error(f"Export failed: {e}")
        return 1


def cmd_status(args: argparse.Namespace) -> int:
    """Show export status command handler."""
    state = ExportState()
    summary = state.get_summary()
    
    print("\n" + "=" * 60)
    print("ZENDESK INCREMENTAL EXPORT STATUS")
    print("=" * 60)
    
    print("\nTickets Export:")
    print(f"  - Has saved cursor: {summary['tickets']['has_cursor']}")
    print(f"  - Last export: {summary['tickets']['last_export'] or 'Never'}")
    print(f"  - Total exported: {summary['tickets']['total_exported']:,}")
    
    print("\nTicket Events Export:")
    print(f"  - Has saved end_time: {summary['ticket_events']['has_end_time']}")
    print(f"  - Last export: {summary['ticket_events']['last_export'] or 'Never'}")
    print(f"  - Total exported: {summary['ticket_events']['total_exported']:,}")
    
    if summary['recent_exports']:
        print("\nRecent Exports:")
        for export in summary['recent_exports']:
            print(f"  - {export['timestamp']}: {export['type']} ({export['count']:,} items)")
    
    print("=" * 60 + "\n")
    return 0


def cmd_reset(args: argparse.Namespace) -> int:
    """Reset export state command handler."""
    state = ExportState()
    
    if args.confirm:
        state.reset(args.type)
        print(f"Reset complete for: {args.type or 'all exports'}")
        return 0
    else:
        print(f"This will reset the export state for: {args.type or 'all exports'}")
        print("Run with --confirm to proceed.")
        return 1


def cmd_list_fields(args: argparse.Namespace) -> int:
    """List available ticket fields."""
    print("\nAvailable Ticket Fields:")
    print("-" * 40)
    
    for field, enabled in TicketFields.FIELD_CONFIG.items():
        status = "[x]" if enabled else "[ ]"
        print(f"  {status} {field}")
    
    print("\nTo modify fields, edit config.py TicketFields.FIELD_CONFIG")
    return 0


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Zendesk Incremental Export Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  Initial ticket export from a specific date:
    python main.py tickets --start-time 2024-01-01
  
  Continue from last export (incremental):
    python main.py tickets --continue
  
  Export last 30 days of tickets:
    python main.py tickets --days-ago 30
  
  Export without comments (faster):
    python main.py tickets --start-time 2024-01-01 --no-comments
  
  Check export status:
    python main.py status
  
  Reset export state:
    python main.py reset --confirm
        """
    )
    
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose/debug logging"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Tickets command
    tickets_parser = subparsers.add_parser(
        "tickets",
        help="Export tickets incrementally"
    )
    tickets_parser.add_argument(
        "--start-time",
        help="Start time (YYYY-MM-DD or Unix timestamp)"
    )
    tickets_parser.add_argument(
        "--days-ago",
        type=int,
        help="Export tickets from N days ago"
    )
    tickets_parser.add_argument(
        "--continue",
        dest="use_continue",
        action="store_true",
        help="Continue from last saved cursor"
    )
    tickets_parser.add_argument(
        "--no-comments",
        dest="include_comments",
        action="store_false",
        default=True,
        help="Skip fetching comments (faster export)"
    )
    tickets_parser.set_defaults(func=cmd_export_tickets)
    
    # Events command
    events_parser = subparsers.add_parser(
        "events",
        help="Export ticket events incrementally"
    )
    events_parser.add_argument(
        "--start-time",
        help="Start time (YYYY-MM-DD or Unix timestamp)"
    )
    events_parser.add_argument(
        "--days-ago",
        type=int,
        help="Export events from N days ago"
    )
    events_parser.add_argument(
        "--continue",
        dest="use_continue",
        action="store_true",
        help="Continue from last saved end_time"
    )
    events_parser.add_argument(
        "--no-comments",
        dest="include_comments",
        action="store_false",
        default=True,
        help="Skip sideloading comment events"
    )
    events_parser.set_defaults(func=cmd_export_events)
    
    # Status command
    status_parser = subparsers.add_parser(
        "status",
        help="Show export status and history"
    )
    status_parser.set_defaults(func=cmd_status)
    
    # Reset command
    reset_parser = subparsers.add_parser(
        "reset",
        help="Reset export state"
    )
    reset_parser.add_argument(
        "--type",
        choices=["tickets", "events"],
        help="Reset only specific export type (default: all)"
    )
    reset_parser.add_argument(
        "--confirm",
        action="store_true",
        help="Confirm the reset operation"
    )
    reset_parser.set_defaults(func=cmd_reset)
    
    # Fields command
    fields_parser = subparsers.add_parser(
        "fields",
        help="List available ticket fields"
    )
    fields_parser.set_defaults(func=cmd_list_fields)
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    setup_logging(args.verbose)
    
    try:
        ZendeskConfig.validate()
    except ValueError as e:
        logging.error(str(e))
        return 1
    
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
