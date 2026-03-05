# dbug-py

The official Python agent for [dbug desktop](https://github.com/dbugapp).

Send any Python value — dicts, dataclasses, objects, functions, whatever — straight to the dbug desktop app for instant inspection and visualization. No configuration required.

---

## Requirements

The **dbug desktop app** must be installed and running before sending data.

---

## Installation

```bash
pip install dbug-py
```

Or with your preferred tool:

```bash
uv add dbug-py
poetry add dbug-py
```

---

## Usage

```python
import dbug

# Send anything
dbug.send({"message": "Hello world", "data": [1, 2, 3]})

# Send multiple payloads at once — each appears separately
dbug.send(current_user, request_headers, {"status": 200})

# Send primitives, objects, functions, all of it
dbug.send("just a string", 42, some_object)
```

### Custom endpoint

The default endpoint is `http://127.0.0.1:53821`. Override it when needed (e.g. Docker):

```python
dbug.set_endpoint("http://host.docker.internal:53821")
```

---

## What gets serialized

dbug-py safely handles types that would otherwise choke a plain `json.dumps()`:

| Type | Output |
|------|--------|
| `dict`, `list`, `tuple` | Native JSON |
| `set` | Sorted JSON array |
| `None`, `bool`, `int`, `float`, `str` | Native JSON |
| `Enum` | Underlying `.value` |
| `datetime`, `date`, `time` | ISO 8601 string |
| `Decimal` | String |
| `complex` | `{"real": ..., "imag": ...}` |
| `bytes` / `bytearray` | Hex string |
| `range` | Expanded list |
| Functions / methods | Name, signature, source code, module, async flag |
| Custom objects | `ClassName.field` key map (private attrs noted) |
| Circular references | `"[circular]"` placeholder |

---

## API

### `dbug.send(*payloads)`

Sends each payload individually to the dbug desktop app. Non-blocking with a 500 ms timeout per request.

```python
dbug.send(payload1, payload2, ...)
```

### `dbug.set_endpoint(url)`

Sets a custom endpoint URL.

```python
dbug.set_endpoint("http://host.docker.internal:53821")
```

---

## Development

```bash
git clone https://github.com/dbugapp/dbug-py
cd dbug-py
pip install requests
python -m unittest test_dbug -v
```

---

## License

MIT
