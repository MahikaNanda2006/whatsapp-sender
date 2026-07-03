import pandas as pd
import math

from db import get_db
from templates import get_template_for_sending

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
    log_callback=print
):
    sent = 0
    skipped = 0
    failed = 0

    template = get_template_for_sending(template_name)

    if template is None:
        log_callback("[ERROR] Template not found or inactive")
        return

    image_id = template["image_id"]
    has_header_image = bool(image_id)


    # Load Excel
    try:
        df = pd.read_excel(excel_path)
    except Exception as e:
        log_callback(f"[ERROR] Failed to read Excel file: {e}")
        return

    # Column validation
    if phone_column not in df.columns:
        log_callback(f"[ERROR] Missing column: {phone_column}")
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

        '''# Parameter extraction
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
'''
        # Build payload
        
        if has_header_image:
            payload ={
              "messaging_product": "whatsapp",
              "to": phone,
              "type": "template",
              "template":
              {
                "name": template_name,
                "language": { "code": "en" },
                "components":
                [
                  {
                    "type": "header",
                    "parameters":
                    [
                      {
                        "type": "image",
                        "image":
                        {
                          "id": image_id
                        }
                      }
                    ]
                  }
                ]
              }
            }


        else:
            payload = {
                "messaging_product": "whatsapp",
                "to": phone,
                "type": "template",
                "template": {
                    "name": template_name,
                    "language": {"code": "en"},
                    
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

    '''save_msg(
    sender="ME",
    body=f"[TEMPLATE] {template_name}",
    mtype="sent",
    chat_with=phone
    )

    
'''
def parse_excel_for_preview(excel_path: str, phone_column: str):
    import pandas as pd

    df = pd.read_excel(excel_path)

    if phone_column not in df.columns:
        raise ValueError(f"Missing column: {phone_column}")

    rows = []

    for index, row in df.iterrows():
        row_num = index + 2
        raw_phone = row[phone_column]

        phone = normalize_phone(raw_phone)
        valid = is_valid_phone(phone)

        rows.append({
            "row_number": row_num,
            "raw_phone": None if pd.isna(raw_phone) else str(raw_phone),
            "phone": phone,
            "is_valid": valid
        })

    return rows

def send_bulk_messages_from_rows(
    rows,
    template_name: str,
    bulk_run_id: int,
    log_callback=print
):
    
    template = get_template_for_sending(template_name)
    if not template:
        log_callback("[ERROR] Template not found")
        return

    image_id = template["image_id"]
    has_header_image = bool(image_id)

    with get_db() as conn:
        for r in rows:
            phone = r["phone"]
            row_num = r["row_number"]

            if not phone:
                log_callback(f"[SKIP] Row {row_num} — invalid phone")
                continue

            payload = {
                "messaging_product": "whatsapp",
                "to": phone,
                "type": "template",
                "template": {
                    "name": template_name,
                    "language": {"code": "en"}
                }
            }

            if has_header_image:
                payload["template"]["components"] = [{
                    "type": "header",
                    "parameters": [{
                        "type": "image",
                        "image": {"id": image_id}
                    }]
                }]

            try:
                send_message(payload)
                log_callback(f"[OK] Sent to {phone}")
                conn.execute(
                    """
                    INSERT INTO bulk_run_recipients
                    (bulk_run_id, row_number, phone, status)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (bulk_run_id, row_num, phone, "sent")
                )
                conn.commit()

            except Exception as e:
                log_callback(f"[FAIL] {phone} — {e}")
                conn.execute(
                    """
                    INSERT INTO bulk_run_recipients
                    (bulk_run_id, row_number, phone, status, error)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (bulk_run_id, row_num, phone, "failed", str(e))
                )
                conn.commit()
