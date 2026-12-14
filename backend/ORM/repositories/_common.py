"""Shared input and calendar rules for the public repositories."""
from datetime import datetime
from zoneinfo import ZoneInfo


NEW_YORK = ZoneInfo("America/New_York")


def business_date():
    return datetime.now(NEW_YORK).date()


def validate_limit(limit):
    if limit is not None and (type(limit) is not int or limit <= 0):
        raise ValueError("Limit must be positive and an integer")
