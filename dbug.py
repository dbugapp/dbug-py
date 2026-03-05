import json
import time
import inspect
import requests
from typing import Any, Set

# Default endpoint (matches dbug-js and dbug-go)
# For docker: "http://host.docker.internal:53821"
_endpoint = "http://127.0.0.1:53821"


def set_endpoint(url: str):
    """Sets a custom endpoint for the Dbug output."""
    global _endpoint
    _endpoint = url


def send(*payloads: Any):
    """Serializes and sends each payload individually to the dbug desktop app."""
    session = requests.Session()

    for payload in payloads:
        try:
            json_str = _stringify(payload)
        except Exception as e:
            error_data = {
                "_error_": "Serialization failed during Send",
                "_reason_": str(e),
                "_type_": type(payload).__name__,
            }
            json_str = json.dumps(error_data, indent=2)

        try:
            session.post(
                _endpoint,
                data=json_str,
                headers={"Content-Type": "application/json"},
                timeout=0.5,
            )
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout):
            print(
                "[dbug] Failed to connect or timed out. Is the dbug desktop app running? "
                "Download: http://github.com/dbugapp"
            )
        except requests.RequestException as e:
            print(f"[dbug] An unexpected error occurred: {e}")

        time.sleep(0.005)


def _stringify(data: Any) -> str:
    """Entry point for sanitizing and formatting the data."""
    safe_data = _sanitize(data, set())
    return json.dumps(safe_data, indent=2, ensure_ascii=False)


def _sanitize(data: Any, seen: Set[int]) -> Any:
    """
    Recursively inspects and cleans objects for JSON serialization.
    Handles circular references and extracts metadata from complex types.
    """
    import datetime
    import decimal
    import enum

    if data is None:
        return None

    # Handle circular references using object IDs
    obj_id = id(data)
    if obj_id in seen:
        return "[circular]"

    # bool must come before int (bool is a subclass of int in Python)
    if isinstance(data, bool):
        return data

    if isinstance(data, (int, float, str)):
        return data

    # Enum: serialize the underlying value
    if isinstance(data, enum.Enum):
        return _sanitize(data.value, seen)

    # datetime types: ISO 8601 string
    if isinstance(data, (datetime.datetime, datetime.date, datetime.time)):
        return data.isoformat()

    # Decimal: string representation
    if isinstance(data, decimal.Decimal):
        return str(data)

    # Complex numbers
    if isinstance(data, complex):
        return {"real": data.real, "imag": data.imag}

    # bytes/bytearray: hex string
    if isinstance(data, (bytes, bytearray)):
        return data.hex()

    # range: expand to list
    if isinstance(data, range):
        return list(data)

    # Collections
    if isinstance(data, (list, tuple)):
        seen.add(obj_id)
        res = [_sanitize(item, seen) for item in data]
        seen.remove(obj_id)
        return res

    if isinstance(data, set):
        seen.add(obj_id)
        res = [_sanitize(item, seen) for item in sorted(data, key=str)]
        seen.remove(obj_id)
        return res

    if isinstance(data, dict):
        seen.add(obj_id)
        res = {str(k): _sanitize(v, seen) for k, v in data.items()}
        seen.remove(obj_id)
        return res

    # Functions / Methods (non-class callables)
    if callable(data) and not isinstance(data, type):
        name = getattr(data, "__name__", None) or "anonymous"
        sig = str(inspect.signature(data)) if not inspect.isbuiltin(data) else "(...)"

        details: dict = {
            "module": getattr(data, "__module__", "builtin"),
            "is_async": inspect.iscoroutinefunction(data),
        }

        try:
            details["code"] = inspect.getsource(data).splitlines()
        except (OSError, TypeError):
            pass

        return {f"func {name}{sig}": details}

    # Custom Objects / Classes
    if hasattr(data, "__dict__") or hasattr(data, "__slots__"):
        seen.add(obj_id)
        class_name = data.__class__.__name__
        result = {}

        # Collect attrs from both __dict__ and __slots__ (classes can have both)
        attrs: dict = {}
        if hasattr(data, "__dict__"):
            attrs.update(data.__dict__)
        if hasattr(data, "__slots__"):
            for slot in data.__slots__:
                if slot not in attrs and hasattr(data, slot):
                    attrs[slot] = getattr(data, slot)

        for key, value in attrs.items():
            full_key = f"{class_name}.{key}"
            if key.startswith("_"):
                result[full_key] = f"{key} [private]"
            else:
                result[full_key] = _sanitize(value, seen)

        seen.remove(obj_id)
        return result

    # Fallback for anything else
    return str(data)


def send_testable(payload: Any) -> str:
    """Helper for testing serialization logic."""
    return _stringify(payload)
