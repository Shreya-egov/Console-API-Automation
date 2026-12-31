"""Shared helpers for campaign-related tests.

Consolidates the request-info builder, campaign-id persistence, campaign
search, and a generic status poller that were previously duplicated across
the test modules.
"""
import json
import os
import time
import uuid

from utils.data_loader import load_payload
from utils.config import tenantId, locale, SERVICE_PROJECT_FACTORY

PROJECT_FACTORY_BASE = SERVICE_PROJECT_FACTORY

# campaign_ids.json lives under data/outputs/ at the repo root. This module is
# in utils/, so ".." resolves to the repo root just like it did from tests/.
_OUTPUT_PATH = os.path.join(
    os.path.dirname(__file__), "..", "data", "outputs", "campaign_ids.json"
)


# --- Request Info ---

def get_campaign_request_info(token: str) -> dict:
    """Build a RequestInfo block with the Campaign Manager role."""
    return {
        "apiId": "Rainmaker",
        "authToken": token,
        "userInfo": {
            "id": 31582,
            "uuid": "4687260d-1b70-4262-b280-31a61534583e",
            "userName": "ACM11",
            "name": "ACM11",
            "mobileNumber": "9678012445",
            "emailId": "acm@gmail.com",
            "locale": None,
            "type": "EMPLOYEE",
            "roles": [
                {
                    "name": "Campaign Manager",
                    "code": "CAMPAIGN_MANAGER",
                    "tenantId": tenantId,
                }
            ],
            "active": True,
            "tenantId": tenantId,
            "permanentCity": None,
        },
        "msgId": f"{uuid.uuid4()}|{locale}",
        "plainAccessRequest": {},
    }


# --- Campaign ID Persistence ---

def load_campaign_ids():
    """Load campaign IDs from data/outputs/campaign_ids.json (or None)."""
    if os.path.exists(_OUTPUT_PATH):
        with open(_OUTPUT_PATH, "r") as f:
            return json.load(f)
    return None


def save_campaign_ids(data):
    """Persist campaign data to data/outputs/campaign_ids.json."""
    os.makedirs(os.path.dirname(_OUTPUT_PATH), exist_ok=True)
    with open(_OUTPUT_PATH, "w") as f:
        json.dump(data, f, indent=2)


# --- Campaign Search ---

def search_campaign(token, client, campaign_number=None, campaign_id=None):
    """Search for a campaign by campaign number and/or ID."""
    payload = load_payload("campaign", "search_campaign.json")
    payload["RequestInfo"] = get_campaign_request_info(token)
    payload["CampaignDetails"]["tenantId"] = tenantId

    if campaign_number:
        payload["CampaignDetails"]["campaignNumber"] = campaign_number
    elif "campaignNumber" in payload["CampaignDetails"]:
        # Remove empty campaignNumber when searching by ID only.
        del payload["CampaignDetails"]["campaignNumber"]

    if campaign_id:
        payload["CampaignDetails"]["ids"] = [campaign_id]

    url = f"{PROJECT_FACTORY_BASE}/search"
    return client.post(url, payload)


# --- Generic Status Poller ---

def poll_until(poll_fn, success="completed", failure="failed",
               max_attempts=60, delay=5, label="status"):
    """Poll ``poll_fn`` until a terminal status is reached.

    ``poll_fn`` is called each attempt and must return a
    ``(status, response, payload)`` tuple, where ``status`` is the current
    status string (or None if it could not be read), ``response`` is the raw
    HTTP response, and ``payload`` is any extra value to bubble up (e.g. a
    fileStoreId).

    Returns ``(response, success, payload)`` where ``success`` is True only
    when ``status == success``.
    """
    response, payload = None, None
    for attempt in range(1, max_attempts + 1):
        status, response, payload = poll_fn()
        if status is not None:
            print(f"  Attempt {attempt}: {label} = {status}")
        if status == success:
            print(f"  Reached '{success}' after {attempt} attempt(s)")
            return response, True, payload
        if status == failure:
            print(f"  Reached '{failure}'. Stopping poll.")
            return response, False, payload
        if attempt < max_attempts:
            print(f"  Waiting for '{success}'... (attempt {attempt}/{max_attempts})")
            time.sleep(delay)

    print(f"  Did not reach '{success}' after {max_attempts} attempts")
    return response, False, payload
