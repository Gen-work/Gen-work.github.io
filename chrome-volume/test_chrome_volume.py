"""Offline safety tests. No Windows calls, recording or changes to real sessions."""
import contextlib
import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import chrome_volume as tool


DROP = 10 ** (-18 / 20)


class Session:
    key = "test"

    def __init__(self):
        self.gains = [DROP, DROP]
        self.writes = []

    def state(self):
        return dict(active=True, muted=False, master=1, channels=self.gains)

    def write(self, values):
        self.writes.append(values)
        self.gains = values


class Guards(unittest.TestCase):
    def test_match_only_uniform_steps(self):
        for n in range(1, 5):
            self.assertEqual(tool.signature([DROP ** n] * 4), -18 * n)
        for gains in ([], [1, 1], [0, 0], [DROP, DROP / 2], [0.2, 0.2], [float("nan")]):
            self.assertIsNone(tool.signature(gains))

    def test_no_guessing(self):
        session = Session()
        for options in ([], [session, session]):
            with self.assertRaises(RuntimeError):
                tool.one(options, session.key)
        for update in ({"active": False}, {"muted": True}, {"master": 0.6}):
            with self.assertRaises(RuntimeError):
                tool.check_target({**session.state(), **update}, session.gains)

    def test_preview_is_read_only(self):
        session = Session()
        args = SimpleNamespace(restore=session.key, confirm_unity=False, undo=None)
        with contextlib.redirect_stdout(io.StringIO()):
            tool.change([session], args)
        self.assertFalse(session.writes)

    @patch.object(tool.time, "sleep", return_value=None)
    @patch.object(tool, "guard", return_value=None)
    def test_ramp_and_undo(self, guard, sleep):
        session = Session()
        original = session.gains
        tool.ramp(session, original, [1, 1])
        self.assertTrue(tool.same(session.gains, [1, 1]))
        self.assertGreater(len(session.writes), 1)
        tool.ramp(session, [1, 1], original)
        self.assertTrue(tool.same(session.gains, original))

    def test_abort_during_capture_or_manual_edit(self):
        session = Session()
        with patch.object(tool, "guard", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            tool.ramp(session, session.gains, [1, 1])
        self.assertFalse(session.writes)

        def edit():
            if session.writes:
                session.gains = [0.4, 0.3]

        with patch.object(tool, "guard", side_effect=edit), patch.object(tool.time, "sleep"), \
                self.assertRaises(RuntimeError):
            tool.ramp(session, session.gains, [1, 1])
        self.assertEqual(session.gains, [0.4, 0.3])


if __name__ == "__main__":
    unittest.main()
