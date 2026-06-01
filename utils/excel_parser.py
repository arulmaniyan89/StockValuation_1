import io
import xml.etree.ElementTree as ET
import pandas as pd

# Exact-match column names (case-insensitive, stripped)
_TICKER_COLUMN_EXACT = {
    "ticker", "symbol", "stock", "scrip", "code", "name",
    "scrip code", "stock symbol", "trading symbol", "nse symbol",
    "bse code", "isin", "instrument", "security", "equity",
}

# Keywords used for partial-match fallback
_TICKER_COLUMN_KEYWORDS = ["ticker", "symbol", "scrip", "stock", "code", "isin"]

# Suffix applied per exchange selection
EXCHANGE_SUFFIX = {
    "NSE": ".NS",
    "BSE": ".BO",
    "US":  "",
}

# Values in the ticker column that should be ignored
_SKIP_VALUES = {
    "NAN", "NONE", "NULL", "TICKER", "SYMBOL", "STOCK",
    "SCRIP", "CODE", "NAME", "ISIN", "N/A", "NA", "-", "",
}

# SpreadsheetML namespace (Office 2003 XML Spreadsheet)
_SSML_NS = "urn:schemas-microsoft-com:office:spreadsheet"


def _is_spreadsheetml(data: bytes) -> bool:
    """Return True if the bytes look like a Microsoft SpreadsheetML XML file."""
    head = data[:200].lstrip()
    return (
        head.startswith(b"<?xml") and
        b"schemas-microsoft-com:office:spreadsheet" in data[:1024]
    )


def _parse_spreadsheetml(data: bytes) -> pd.DataFrame:
    """
    Parse a Microsoft SpreadsheetML (XML Spreadsheet 2003) file.

    These files have a .xls extension but start with <?xml ... and use the
    namespace urn:schemas-microsoft-com:office:spreadsheet.  Neither openpyxl
    nor xlrd can read them — we parse with xml.etree.ElementTree instead.

    Returns a DataFrame where every row is a data row (no artificial header is
    imposed; callers receive row 0 as data, not as column names).
    """
    def _t(name: str) -> str:
        return f"{{{_SSML_NS}}}{name}"

    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError(f"SpreadsheetML XML parse error: {exc}") from exc

    worksheet = root.find(f".//{_t('Worksheet')}")
    if worksheet is None:
        return pd.DataFrame()

    table = worksheet.find(f".//{_t('Table')}")
    if table is None:
        return pd.DataFrame()

    all_rows: list[list[str]] = []
    max_cols = 0

    for row_elem in table.findall(_t("Row")):
        col_idx = 0
        row_dict: dict[int, str] = {}

        for cell_elem in row_elem.findall(_t("Cell")):
            # ss:Index is 1-based and skips empty cells (sparse representation)
            idx_attr = cell_elem.get(f"{{{_SSML_NS}}}Index")
            if idx_attr:
                col_idx = int(idx_attr) - 1

            data_elem = cell_elem.find(_t("Data"))
            value = (data_elem.text or "").strip() if data_elem is not None else ""
            row_dict[col_idx] = value
            col_idx += 1

        if row_dict:
            max_cols = max(max_cols, max(row_dict.keys()) + 1)
        all_rows.append(row_dict)

    if not all_rows:
        return pd.DataFrame()

    # Build a dense list-of-lists, then wrap in a DataFrame.
    # We deliberately pass header=None equivalent: columns are 0, 1, 2 …
    # so the first data row is never silently consumed as a header.
    dense = [[row.get(c, "") for c in range(max_cols)] for row in all_rows]
    return pd.DataFrame(dense)   # integer column labels; all rows are data


def _looks_like_ticker(text: str) -> bool:
    """
    Return True if *text* resembles an exchange ticker symbol rather than a
    human-readable column header.

    Heuristics:
    - 1–15 characters
    - Only uppercase letters, digits, hyphens, or dots
    - Not a known header word
    """
    t = text.strip().upper()
    if not t or t in _SKIP_VALUES:
        return False
    if len(t) > 15:
        return False
    allowed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-&")
    return all(c in allowed for c in t)


def parse_tickers(uploaded_file) -> tuple[list[str], list[str]]:
    """
    Parse an Excel / CSV upload and return (raw_tickers, warnings).

    raw_tickers : cleaned, uppercase ticker strings — no suffix applied here.
    warnings    : human-readable diagnostic messages.

    Supports:
    - .xlsx / .xlsm  via openpyxl
    - .xls (binary BIFF) via xlrd (if installed)
    - .xls (SpreadsheetML XML) via built-in xml.etree.ElementTree
    - .csv  via pandas read_csv

    The caller is responsible for calling apply_exchange_suffix() afterwards.
    """
    fname = (getattr(uploaded_file, "name", "") or "").lower()

    # ── Read raw bytes so we can inspect the magic header ─────────────────
    try:
        raw_bytes = uploaded_file.read()
    except Exception as exc:
        return [], [f"Could not read file bytes: {exc}"]
    # Always reset so subsequent reads work
    if hasattr(uploaded_file, "seek"):
        uploaded_file.seek(0)

    # ── Choose read strategy ───────────────────────────────────────────────
    df: pd.DataFrame | None = None
    df_has_no_header = False   # True when we read with header=None
    read_error: str | None = None

    if fname.endswith(".csv"):
        try:
            df = pd.read_csv(io.BytesIO(raw_bytes))
        except Exception as exc:
            read_error = str(exc)

    elif _is_spreadsheetml(raw_bytes):
        # ── SpreadsheetML: .xls that is actually XML ──────────────────────
        try:
            df = _parse_spreadsheetml(raw_bytes)
            df_has_no_header = True   # all rows are data rows
        except Exception as exc:
            read_error = str(exc)

    else:
        # ── Standard Excel (binary .xls or .xlsx) ─────────────────────────
        for engine in ("openpyxl", None):
            try:
                kwargs: dict = {"engine": engine} if engine else {}
                df = pd.read_excel(io.BytesIO(raw_bytes), **kwargs)
                read_error = None
                break
            except Exception as exc:
                read_error = str(exc)

    if df is None:
        return [], [f"Could not read file: {read_error}"]

    if df.empty:
        return [], ["Uploaded file is empty."]

    # ── Auto-detect the ticker column ──────────────────────────────────────
    ticker_col: int | str | None = None
    col_used_note = ""
    header_is_ticker = False   # True when the column label itself is a ticker

    if df_has_no_header:
        # All rows are data; use column 0 directly
        ticker_col = 0
        col_used_note = "No header row detected (SpreadsheetML format) — using all rows as tickers."
    else:
        # 1. Exact match
        for col in df.columns:
            if str(col).strip().lower() in _TICKER_COLUMN_EXACT:
                ticker_col = col
                col_used_note = f'Column "{col}" matched by name.'
                break

        # 2. Partial / keyword match
        if ticker_col is None:
            for col in df.columns:
                col_lower = str(col).strip().lower()
                if any(kw in col_lower for kw in _TICKER_COLUMN_KEYWORDS):
                    ticker_col = col
                    col_used_note = f'Column "{col}" matched by keyword.'
                    break

        # 3. Fallback: first column
        if ticker_col is None:
            ticker_col = df.columns[0]
            col_name_str = str(ticker_col).strip()
            if _looks_like_ticker(col_name_str):
                # The pandas "header" is actually a data row (file has no header)
                header_is_ticker = True
                col_used_note = (
                    f'No recognised column header found. '
                    f'"{col_name_str}" looks like a ticker — treating it as data too.'
                )
            else:
                col_used_note = (
                    f'No recognised column found — '
                    f'using first column "{col_name_str}".'
                )

    # ── Extract and clean tickers ──────────────────────────────────────────
    raw: list[str] = df[ticker_col].dropna().astype(str).tolist()

    # If the column label itself is a ticker (no-header file), prepend it
    if header_is_ticker:
        raw = [str(ticker_col)] + raw

    tickers: list[str] = []
    warnings: list[str] = []
    seen: set[str] = set()

    for raw_ticker in raw:
        # Strip any existing exchange suffix — the UI exchange selector owns
        # which suffix gets applied.
        t = raw_ticker.strip().upper()
        for sfx in (".NS", ".BO"):
            if t.endswith(sfx):
                t = t[: -len(sfx)]
                break

        if not t or t in _SKIP_VALUES:
            continue
        if t in seen:
            continue
        seen.add(t)
        tickers.append(t)

    if not tickers:
        warnings.append(
            f"No valid tickers found. {col_used_note} "
            "Make sure your file has a column named Ticker / Symbol / Stock / Scrip."
        )
    else:
        warnings.append(col_used_note)

    return tickers, warnings


def apply_exchange_suffix(tickers: list[str], exchange: str) -> list[str]:
    """
    Append the exchange suffix to every ticker that does not already have one.

    Tickers that already contain a '.' (e.g. manually typed 'BRK.B') are
    left untouched so the user can still mix exchanges via manual input.
    """
    suffix = EXCHANGE_SUFFIX.get(exchange, "")
    result = []
    for t in tickers:
        result.append(t if "." in t else t + suffix)
    return result
