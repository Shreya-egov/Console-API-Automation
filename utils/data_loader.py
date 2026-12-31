import json
import os
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta

from utils.config import projectType, hierarchyType, boundaryCode


def get_tomorrow_timestamp():
    """
    Get tomorrow's date at midnight as a Unix timestamp in milliseconds.
    """
    tomorrow = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    return int(tomorrow.timestamp() * 1000)


def get_one_month_later_timestamp():
    """
    Get the date one month after tomorrow at 23:59:59 as a Unix timestamp in milliseconds.
    """
    tomorrow = datetime.now().replace(hour=23, minute=59, second=59, microsecond=0) + timedelta(days=1)
    one_month_later = tomorrow + relativedelta(months=1)
    return int(one_month_later.timestamp() * 1000)


def get_tomorrow_iso():
    """
    Get tomorrow's date in ISO format (for cycleData).
    """
    tomorrow = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    return tomorrow.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def get_one_month_later_iso():
    """
    Get the date one month after tomorrow in ISO format (for cycleData).
    """
    tomorrow = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    one_month_later = tomorrow + relativedelta(months=1)
    return one_month_later.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def apply_dynamic_dates(payload):
    """
    Apply dynamic dates to a campaign payload.
    Sets startDate to tomorrow and endDate to one month after.
    """
    start_ts = get_tomorrow_timestamp()
    end_ts = get_one_month_later_timestamp()
    start_iso = get_tomorrow_iso()
    end_iso = get_one_month_later_iso()

    if "CampaignDetails" in payload:
        details = payload["CampaignDetails"]

        # Update campaign level dates
        if "startDate" in details:
            details["startDate"] = start_ts
        if "endDate" in details:
            details["endDate"] = end_ts

        # Update cycle dates in deliveryRules
        if "deliveryRules" in details:
            for rule in details["deliveryRules"]:
                if "cycles" in rule:
                    for cycle in rule["cycles"]:
                        if "startDate" in cycle:
                            cycle["startDate"] = start_ts
                        if "endDate" in cycle:
                            cycle["endDate"] = end_ts

        # Update cycleData ISO dates in additionalDetails
        if "additionalDetails" in details:
            add_details = details["additionalDetails"]
            if "cycleData" in add_details and "cycleData" in add_details["cycleData"]:
                for cycle_data in add_details["cycleData"]["cycleData"]:
                    if "fromDate" in cycle_data:
                        cycle_data["fromDate"] = start_iso
                    if "toDate" in cycle_data:
                        cycle_data["toDate"] = end_iso

    return payload


def apply_campaign_variables(payload):
    """
    Inject campaign variables into a campaign payload from config (.env):
      - projectType   (PROJECT_TYPE)
      - hierarchyType  (HIERARCHYTYPE)
      - boundaryCode   (BOUNDARY_CODE)

    The boundaryCode drives both the top-level CampaignDetails.boundaryCode
    field and the root boundary entry (isRoot=True). Any child boundary whose
    parent referenced the old root code is re-pointed to the new root code so
    the boundary tree stays consistent.

    Dynamic dates (startDate=tomorrow, endDate=one month later) are applied too
    via apply_dynamic_dates().
    """
    if "CampaignDetails" not in payload:
        return payload

    details = payload["CampaignDetails"]

    # Only override fields that already exist in the payload.
    if "projectType" in details and projectType is not None:
        details["projectType"] = projectType
    if "hierarchyType" in details and hierarchyType is not None:
        details["hierarchyType"] = hierarchyType
    if "boundaryCode" in details and boundaryCode is not None:
        details["boundaryCode"] = boundaryCode

    # Update the root boundary and re-point its direct children.
    if boundaryCode is not None and "boundaries" in details:
        boundaries = details["boundaries"]
        root = next((b for b in boundaries if b.get("isRoot")), None)
        if root is not None:
            old_root_code = root.get("code")
            root["code"] = boundaryCode
            root["name"] = boundaryCode
            if old_root_code and old_root_code != boundaryCode:
                for b in boundaries:
                    if b.get("parent") == old_root_code:
                        b["parent"] = boundaryCode

    # Apply dynamic start/end dates.
    apply_dynamic_dates(payload)

    return payload


def fill_generated_template(base_path, data_path, output_path=None,
                            sheets=("Boundary List", "Facilities List", "User List")):
    """
    Fill a freshly generated (blank) unified-console template with user data
    from a reference filled template, WITHOUT disturbing the generated
    template's embedded identity.

    For each target sheet, a value from the reference template is copied into
    the base (generated) template ONLY where the base cell is empty. This
    preserves the base template's generation-specific identity cells — the
    hidden ``_h_Meta_h_`` reference sheet and per-row identity columns — while
    injecting only the user-entered data (targets, facility/user selections)
    that the blank generated template lacks.

    Both templates must be generated for the same boundary selection so rows
    line up by index.

    Returns the path of the filled workbook.
    """
    import openpyxl

    base = openpyxl.load_workbook(base_path)
    data = openpyxl.load_workbook(data_path, data_only=True)

    for sheet in sheets:
        if sheet not in base.sheetnames or sheet not in data.sheetnames:
            continue
        bws = base[sheet]
        dws = data[sheet]
        for r in range(1, dws.max_row + 1):
            for c in range(1, dws.max_column + 1):
                value = dws.cell(r, c).value
                if value in (None, ""):
                    continue
                cell = bws.cell(r, c)
                if cell.value in (None, ""):
                    cell.value = value

    if output_path is None:
        output_path = os.path.join(
            os.path.dirname(base_path), "filled_" + os.path.basename(base_path)
        )
    base.save(output_path)
    return output_path


def load_payload(service_name, filename):
    """
    Load a JSON payload file from the payloads/<service_name>/ directory.
    
    Args:
        service_name (str): The name of the microservice folder (e.g., 'household')
        filename (str): The JSON file name (e.g., 'create_household.json')
    
    Returns:
        dict: The loaded JSON as a Python dictionary.
    """
    base_path = os.path.dirname(__file__)  # current directory: utils/
    file_path = os.path.join(base_path, "..", "payloads", service_name, filename)

    with open(os.path.abspath(file_path), 'r', encoding='utf-8') as f:
        return json.load(f)
