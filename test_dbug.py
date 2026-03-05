import json
import unittest
from unittest.mock import patch, MagicMock
from dbug import send_testable, set_endpoint
import dbug


class TestStringify(unittest.TestCase):

    def test_primitive_string(self):
        self.assertEqual(send_testable("hello"), '"hello"')

    def test_primitive_int(self):
        self.assertEqual(send_testable(42), "42")

    def test_primitive_float(self):
        self.assertEqual(send_testable(3.14), "3.14")

    def test_primitive_bool_true(self):
        self.assertEqual(send_testable(True), "true")

    def test_primitive_bool_false(self):
        self.assertEqual(send_testable(False), "false")

    def test_none(self):
        self.assertIsNone(json.loads(send_testable(None)))

    def test_simple_dict(self):
        obj = {"a": 1, "b": "test"}
        self.assertEqual(send_testable(obj), json.dumps(obj, indent=2))

    def test_simple_list(self):
        arr = [1, "test", True]
        self.assertEqual(send_testable(arr), json.dumps(arr, indent=2))

    def test_nested_collections(self):
        data = [1, {"level2": [3, 4]}, 5]
        result = json.loads(send_testable(data))
        self.assertEqual(result[1]["level2"][0], 3)

    def test_tuple(self):
        result = json.loads(send_testable((1, 2, 3)))
        self.assertEqual(result, [1, 2, 3])

    def test_set(self):
        result = json.loads(send_testable({1, 2, 3}))
        self.assertEqual(sorted(result), [1, 2, 3])

    def test_circular_reference(self):
        a: dict = {}
        b = {"parent": a}
        a["child"] = b
        result = json.loads(send_testable(a))
        self.assertEqual(result["child"]["parent"], "[circular]")

    def test_class_serialization(self):
        class User:
            def __init__(self, name, secret):
                self.name = name
                self._secret = secret

        user = User("Alice", "password123")
        result = json.loads(send_testable(user))
        self.assertEqual(result["User.name"], "Alice")
        self.assertEqual(result["User._secret"], "_secret [private]")

    def test_slots_class(self):
        class Point:
            __slots__ = ["x", "y"]

            def __init__(self, x, y):
                self.x = x
                self.y = y

        result = json.loads(send_testable(Point(3, 4)))
        self.assertEqual(result["Point.x"], 3)
        self.assertEqual(result["Point.y"], 4)

    def test_function_metadata(self):
        def my_function(a: int, b: str = "default") -> bool:
            return True

        result = json.loads(send_testable(my_function))
        func_key = next(k for k in result if "my_function" in k)
        self.assertIn("(a: int, b: str = 'default') -> bool", func_key)
        self.assertEqual(result[func_key]["module"], __name__)
        self.assertFalse(result[func_key]["is_async"])

    def test_function_includes_source(self):
        def add(x, y):
            return x + y

        result = json.loads(send_testable(add))
        func_key = next(k for k in result if "add" in k)
        self.assertIn("code", result[func_key])
        source_lines = result[func_key]["code"]
        self.assertTrue(any("return x + y" in line for line in source_lines))

    def test_async_function(self):
        import asyncio

        async def fetch_data(url: str):
            pass

        result = json.loads(send_testable(fetch_data))
        func_key = next(k for k in result if "fetch_data" in k)
        self.assertTrue(result[func_key]["is_async"])

    def test_enum(self):
        import enum

        class Color(enum.Enum):
            RED = 1
            GREEN = 2
            BLUE = 3

        self.assertEqual(json.loads(send_testable(Color.RED)), 1)
        self.assertEqual(json.loads(send_testable(Color.GREEN)), 2)

    def test_enum_string_value(self):
        import enum

        class Status(enum.Enum):
            ACTIVE = "active"
            INACTIVE = "inactive"

        self.assertEqual(json.loads(send_testable(Status.ACTIVE)), "active")

    def test_datetime(self):
        import datetime

        dt = datetime.datetime(2024, 1, 15, 10, 30, 0)
        self.assertEqual(json.loads(send_testable(dt)), "2024-01-15T10:30:00")

    def test_date(self):
        import datetime

        d = datetime.date(2024, 1, 15)
        self.assertEqual(json.loads(send_testable(d)), "2024-01-15")

    def test_time(self):
        import datetime

        t = datetime.time(10, 30, 45)
        self.assertEqual(json.loads(send_testable(t)), "10:30:45")

    def test_decimal(self):
        from decimal import Decimal

        self.assertEqual(json.loads(send_testable(Decimal("3.14159"))), "3.14159")

    def test_complex(self):
        result = json.loads(send_testable(3 + 4j))
        self.assertEqual(result["real"], 3.0)
        self.assertEqual(result["imag"], 4.0)

    def test_bytes(self):
        result = json.loads(send_testable(b"\xde\xad\xbe\xef"))
        self.assertEqual(result, "deadbeef")

    def test_bytearray(self):
        result = json.loads(send_testable(bytearray(b"\x00\xff")))
        self.assertEqual(result, "00ff")

    def test_range(self):
        result = json.loads(send_testable(range(3)))
        self.assertEqual(result, [0, 1, 2])

    def test_bool_not_int(self):
        # bool is a subclass of int; ensure it serializes as bool
        self.assertEqual(send_testable(True), "true")
        self.assertEqual(send_testable(False), "false")


class TestEndpoint(unittest.TestCase):

    def test_endpoint_setting(self):
        original = dbug._endpoint
        try:
            new_url = "http://api.test:8080"
            set_endpoint(new_url)
            self.assertEqual(dbug._endpoint, new_url)
        finally:
            set_endpoint(original)


class TestGo(unittest.TestCase):

    @patch("dbug.requests.Session")
    def test_go_sends_post_request(self, mock_session_cls):
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        dbug.send({"message": "hello"})

        mock_session.post.assert_called_once()
        call_kwargs = mock_session.post.call_args
        self.assertEqual(call_kwargs[1]["headers"], {"Content-Type": "application/json"})

    @patch("dbug.requests.Session")
    def test_go_sends_multiple_payloads_separately(self, mock_session_cls):
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        dbug.send({"a": 1}, {"b": 2}, "third")

        self.assertEqual(mock_session.post.call_count, 3)

    @patch("dbug.requests.Session")
    def test_go_handles_connection_error(self, mock_session_cls):
        import requests as req

        mock_session = MagicMock()
        mock_session.post.side_effect = req.exceptions.ConnectionError("refused")
        mock_session_cls.return_value = mock_session

        with patch("builtins.print") as mock_print:
            dbug.send({"x": 1})
            mock_print.assert_called_once()
            self.assertIn("[dbug]", mock_print.call_args[0][0])
            self.assertIn("dbugapp", mock_print.call_args[0][0])

    @patch("dbug.requests.Session")
    def test_go_handles_timeout(self, mock_session_cls):
        import requests as req

        mock_session = MagicMock()
        mock_session.post.side_effect = req.exceptions.Timeout()
        mock_session_cls.return_value = mock_session

        with patch("builtins.print") as mock_print:
            dbug.send({"x": 1})
            mock_print.assert_called_once()
            self.assertIn("[dbug]", mock_print.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
