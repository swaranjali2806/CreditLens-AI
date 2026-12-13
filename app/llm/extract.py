import hashlib
import json
import os
import re
import time
from pathlib import Path

from app.extraction.fields import extract_fields
from app.llm.client import chat
from app.llm.schemas import SCHEMAS

CACHE = Path(".cache/llm")
COUNTS = {"repairs": 0, "gave_up": 0}

SYSTEM = """You extract fields from the text of an Indian loan-application document.
Return ONE JSON object with exactly the requested keys and nothing else.
Rules:
- Copy values exactly as printed. Never guess or invent a value. Use null if a value is not in the text.
- Money fields are whole-number integers with no commas, currency symbols or decimals.
- Dates must be YYYY-MM-DD (convert from DD/MM/YYYY).
- pay_month is copied as printed, for example "November 2026".
- Account numbers, PAN and IFSC are strings with no spaces.
- The text may come from OCR and may contain mistakes. Extract what is printed and use null if it is unreadable.
"""

HINTS = {
    "salary_slip": "Earnings and deductions are in two columns that OCR may interleave. employer is the first line.",
    "bank_statement": (
        "bank_name is the first line. period_start and period_end come from the Period line. "
        "salary_credit is the credit amount of the transaction whose description starts with SALARY CREDIT. "
        "OCR may separate amounts from their rows; the credit then equals the running balance after that row "
        "minus the balance before it."
    ),
    "id_proof": "address is the full address only, without any footer sentence. dob comes from Date of Birth.",
    "address_proof": "name is the Customer Name. address is the Service Address only, without any footer sentence. issued_on is the Issue Date.",
}

CHECKS = {
    "pan": re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$"),
    "ifsc": re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$"),
    "account_no": re.compile(r"^\d{12}$"),
    "dob": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    "period_start": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    "period_end": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    "issued_on": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
}


def invalid_fields(fields):
    bad = []
    for k, rx in CHECKS.items():
        v = fields.get(k)
        if v is not None and not rx.match(str(v)):
            bad.append(k)
    return bad


def _parse(raw):
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
    return json.loads(raw)


def extract_llm(text, doc_type, validate=True, max_repairs=2):
    model = SCHEMAS[doc_type]
    keys = list(model.model_fields)
    ck = hashlib.sha256(
        json.dumps([os.getenv("LLM_MODEL"), doc_type, text, validate]).encode()
    ).hexdigest()
    cache_file = CACHE / (ck + ".json")
    if cache_file.exists():
        return json.loads(cache_file.read_text())

    system = SYSTEM + HINTS.get(doc_type, "")
    user = f"Document type: {doc_type}\nKeys: {keys}\n\nDocument text:\n{text}"
    raw = chat(system, user)
    result = None

    if not validate:
        try:
            data = _parse(raw)
            result = {k: data.get(k) for k in keys}
        except Exception:
            result = {k: None for k in keys}
    else:
        last = None
        for attempt in range(max_repairs + 1):
            try:
                data = _parse(raw)
                cand = model.model_validate(data).model_dump()
                bad = invalid_fields(cand)
                if not bad:
                    result = cand
                    break
                problem = "These fields have an invalid format: " + ", ".join(bad)
                last = cand
            except (ValueError, TypeError) as e:
                problem = "Invalid JSON or wrong types: " + str(e)[:300]
                last = None
            if attempt == max_repairs:
                if last is not None:
                    for k in invalid_fields(last):
                        last[k] = None
                    result = last
                COUNTS["gave_up"] += 1
                break
            COUNTS["repairs"] += 1
            raw = chat(
                system,
                user + "\n\nYour previous answer:\n" + raw[:2000] + "\n\n" + problem
                + "\nFix it and return the corrected JSON only. Use null for anything you cannot read reliably.",
            )
        if result is None:
            result = {k: None for k in keys}

    CACHE.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(result))
    time.sleep(float(os.getenv("LLM_DELAY", "0") or 0))
    return result


def extract_hybrid(text, doc_type):
    """Regex first. The LLM is called only for fields that are missing or malformed."""
    fields = extract_fields(text, doc_type)
    need = {k for k, v in fields.items() if v is None} | set(invalid_fields(fields))
    if not need:
        return fields
    llm = extract_llm(text, doc_type)
    for k in need:
        fields[k] = llm.get(k)
    return fields
