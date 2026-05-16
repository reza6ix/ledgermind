import re
from typing import List, Dict, Tuple

CITATION_PATTERN = re.compile(r'\[([Hh]\d{3}):([^\]]+)\]')
# Matches numbers: percentages, dollar amounts, plain numbers
NUMBER_PATTERN = re.compile(r'\$[\d,]+(?:\.\d+)?|\d+\.?\d*%|\b\d{4,}\b|\b\d+\.\d{2,}\b')


def verify_citations(text: str, tool_results: List[Dict] = None) -> Tuple[bool, str]:
    """
    Returns (is_verified, error_message).
    Checks:
    1. At least one [HouseID:filename] citation exists in factual answers
    2. If numbers are present, either run_python was called or the number is quoted with a citation
    """
    if tool_results is None:
        tool_results = []

    citations_found = CITATION_PATTERN.findall(text)
    numbers_found = NUMBER_PATTERN.findall(text)

    python_was_run = any(tr.get("tool") == "run_python" for tr in tool_results if isinstance(tr, dict))

    # Write operations (save/update) don't need citations — they're confirmations, not claims
    write_tools_used = any(
        tr.get("tool") in ("update_client_record", "save_meeting_note")
        for tr in tool_results if isinstance(tr, dict)
    )
    if write_tools_used:
        return True, ""

    # If no citations and no run_python was used, fail
    if not citations_found and not python_was_run:
        return False, "No citations [HID:filename] found and run_python was not called."

    # If numbers are present without run_python and without any citations, fail
    if numbers_found and not python_was_run and not citations_found:
        return False, f"Numbers {numbers_found[:3]} found in response but no run_python executed and no citations."

    return True, ""


def extract_citations(text: str) -> List[str]:
    matches = CITATION_PATTERN.findall(text)
    return [f"{hid}:{src}" for hid, src in matches]
