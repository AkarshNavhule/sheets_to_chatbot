import io
import re
import requests
import pandas as pd


def extract_sheet_id(url: str) -> str:
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", url)
    if not match:
        raise ValueError(
            "Could not find a Google Sheet ID in that URL. "
            "Make sure it's a valid Google Sheets link."
        )
    return match.group(1)


def extract_gid(url: str) -> str | None:
    match = re.search(r"gid=(\d+)", url)
    return match.group(1) if match else None


def fetch_sheet(url: str, max_rows: int = 1000, max_chars: int = 60000) -> dict:
    """
    Fetch a public Google Sheet by URL and return parsed data.

    The sheet must be shared as "Anyone with link → Viewer".

    Returns:
        dict with keys:
            df               - pd.DataFrame
            csv_string       - str (truncated CSV for LLM context)
            shape            - (rows, cols) after truncation
            columns          - list of column names
            original_rows    - int (row count before truncation)
            truncated        - bool
            truncation_reason - str or None
    """
    sheet_id = extract_sheet_id(url)
    gid = extract_gid(url)

    export_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"
    if gid:
        export_url += f"&gid={gid}"

    try:
        response = requests.get(export_url, timeout=30)
    except requests.exceptions.Timeout:
        raise ValueError("Request timed out. The sheet may be very large or the network is slow.")
    except requests.exceptions.ConnectionError:
        raise ValueError("Could not connect to Google Sheets. Check your internet connection.")

    if response.status_code == 403:
        raise ValueError(
            "Cannot access this sheet (403 Forbidden). "
            "Go to Share → Change to 'Anyone with link' → Viewer, then try again."
        )
    if response.status_code == 404:
        raise ValueError(
            "Sheet not found (404). Double-check the URL is correct."
        )
    if response.status_code != 200:
        raise ValueError(
            f"Unexpected error fetching sheet (HTTP {response.status_code})."
        )

    try:
        df = pd.read_csv(io.StringIO(response.text))
    except Exception as e:
        raise ValueError(f"Failed to parse sheet as CSV: {e}")

    if df.empty:
        raise ValueError("The sheet appears to be empty.")

    return _apply_truncation(df, max_rows, max_chars)


def _apply_truncation(df: pd.DataFrame, max_rows: int, max_chars: int) -> dict:
    """Shared truncation logic — returns the same dict shape as fetch_sheet."""
    original_rows = len(df)
    truncated = False
    truncation_reason = None

    if len(df) > max_rows:
        df = df.head(max_rows)
        truncated = True
        truncation_reason = f"row limit ({max_rows:,} rows)"

    csv_string = df.to_csv(index=False)
    if len(csv_string) > max_chars:
        lo, hi = 1, len(df)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if len(df.head(mid).to_csv(index=False)) <= max_chars:
                lo = mid
            else:
                hi = mid - 1
        df = df.head(lo)
        csv_string = df.to_csv(index=False)
        truncated = True
        truncation_reason = f"character limit (~{max_chars // 1000}k chars)"

    return {
        "df": df,
        "csv_string": csv_string,
        "shape": df.shape,
        "columns": list(df.columns),
        "original_rows": original_rows,
        "truncated": truncated,
        "truncation_reason": truncation_reason,
    }


def parse_uploaded_file(file_obj, filename: str, max_rows: int = 1000, max_chars: int = 60000) -> dict:
    """
    Parse an uploaded CSV or Excel file and return the same dict shape as fetch_sheet.

    Args:
        file_obj: file-like object (e.g. Streamlit UploadedFile)
        filename: original filename, used to detect format
    """
    name = filename.lower()

    try:
        if name.endswith(".csv"):
            df = pd.read_csv(file_obj)
        elif name.endswith(".xlsx") or name.endswith(".xls"):
            df = pd.read_excel(file_obj)
        else:
            raise ValueError(
                f"Unsupported file type '{filename}'. Please upload a .csv, .xlsx, or .xls file."
            )
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"Failed to parse '{filename}': {e}")

    if df.empty:
        raise ValueError("The uploaded file appears to be empty.")

    return _apply_truncation(df, max_rows, max_chars)
