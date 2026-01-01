import pandas as pd
import math
from templates import TEMPLATES
from whatsapp_api import send_message

def normalize_phone(value) -> str | None:
    """
    Converts Excel phone values to a clean digit string.
    Handles:
    - floats like 918879055433.0
    - strings like "918879055433.0"
    - ints
    - strings with spaces or +
    - NaN / NaT
    """
    # Handle pandas NaN / NaT
    if pd.isna(value):
        return None

    # Convert float -> int (Excel numeric cells)
    if isinstance(value, float):
        value = int(value)

    phone = str(value).strip()

    # Handle float-like strings ending in .0
    if phone.endswith(".0"):
        phone = phone[:-2]

    phone = phone.replace("+", "").replace(" ", "")

    return phone if phone else None



def is_valid_phone(phone: str) -> bool:
    if not phone:
        return False
    if not phone.isdigit():
        return False
    if len(phone) < 10:
        return False
    return True



def is_missing(value) -> bool:
    """
    True if value is NaN, None, or empty after stripping
    """
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    if str(value).strip() == "":
        return True
    return False


def send_bulk_messages(
    excel_path: str,
    phone_column: str,
    template_name: str,
    param_columns: list[str],
    log_callback=print
):
    sent = 0
    skipped = 0
    failed = 0

    # Template validation
    if template_name not in TEMPLATES:
        log_callback("[ERROR] Unknown template")
        return

    expected_params = TEMPLATES[template_name]
    if len(param_columns) != expected_params:
        log_callback(
            f"[ERROR] Template expects {expected_params} params, "
            f"got {len(param_columns)}"
        )
        return

    # Load Excel
    try:
        df = pd.read_excel(excel_path)
    except Exception as e:
        log_callback(f"[ERROR] Failed to read Excel file: {e}")
        return

    # Column validation
    for col in [phone_column] + param_columns:
        if col not in df.columns:
            log_callback(f"[ERROR] Missing column: {col}")
            return

    # Iterate rows
    for index, row in df.iterrows():
        row_num = index + 2  # Excel row number (header is row 1)

        raw_phone = row[phone_column]

        # Missing phone
        if is_missing(raw_phone):
            log_callback(f"[SKIP] Row {row_num} — missing phone number")
            skipped += 1
            continue

        phone = normalize_phone(raw_phone)

        # Invalid phone
        if not is_valid_phone(phone):
            log_callback(f"[SKIP] Row {row_num} — invalid phone number ({phone})")
            skipped += 1
            continue

        # Parameter extraction
        params = []
        missing_param = False

        for col in param_columns:
            value = row[col]
            if is_missing(value):
                log_callback(
                    f"[SKIP] {phone} — missing parameter '{col}' (row {row_num})"
                )
                skipped += 1
                missing_param = True
                break
            params.append(str(value).strip())

        if missing_param:
            continue

        # Build payload
        payload = {
            "messaging_product": "whatsapp",
            "to": phone,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": "en"},
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": p} for p in params
                        ] if expected_params > 0 else []
                    }
                ]
            }
        }

        # Send message
        try:
            send_message(payload)
            log_callback(f"[OK] Sent to {phone}")
            sent += 1
            print(payload)
        except Exception as e:
            log_callback(f"[FAIL] {phone} — {e}")
            failed += 1

    # Summary
    log_callback("")
    log_callback("Summary:")
    log_callback(f"Sent: {sent}")
    log_callback(f"Skipped: {skipped}")
    log_callback(f"Failed: {failed}")
