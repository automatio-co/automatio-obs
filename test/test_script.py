"""python3 -m unittest discover -s test"""

import importlib.util
import os
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).parent))
from stand_in import StandIn

sys.modules["obspython"] = MagicMock()  # exists only inside OBS; e2e/run.sh tests the script there
spec = importlib.util.spec_from_file_location("script", Path(__file__).parents[1] / "automatio-obs.py")
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)

RUNNING = {"jobId": "job-1", "status": "running"}


class RunTest(unittest.TestCase):
    def go(self, *answers, is_wanted=lambda: True):
        self.server = StandIn(*answers)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        os.environ["AUTOMATIO_API_URL"] = self.server.url
        return script.run("test-key", script.goal(" Newest version of OBS? ", 12), is_wanted, pause=lambda _: None)

    def test_a_task_from_start_to_answer(self):
        self.assertEqual(self.go((200, RUNNING), (200, RUNNING), (200, {**RUNNING, "status": "completed", "result": " 33.1 "})), "33.1")
        self.assertEqual(
            self.go((200, {**RUNNING, "status": "completed", "result": "I have the facts. Here is the text:\n\n=== TEXT ===\n\n33.1\n"})),
            "33.1",
        )
        method, path, key, body = self.server.calls[0]
        self.assertEqual((method, path, key), ("POST", "/api/v1/agent", "Bearer test-key"))
        self.assertTrue(body["goal"].startswith("Newest version of OBS?\n\n"))
        self.assertIn("at most 12 words", body["goal"])

    def test_a_lost_answer_never_starts_a_second_task(self):
        self.go((503, {}), (200, RUNNING), (500, {}), (200, {**RUNNING, "status": "completed", "result": "33.1"}))
        first, second = (call[3] for call in self.server.calls[:2])
        self.assertEqual(first["idempotencyKey"], second["idempotencyKey"])

    def test_a_refusal_says_what_to_do_and_is_not_repeated(self):
        with self.assertRaisesRegex(script.ApiError, "No credits left. Add credits."):
            self.go((402, {"error": "No credits left", "remedy": {"action": "Add credits."}}))
        self.assertEqual(len(self.server.calls), 1)

    def test_other_ends(self):
        for status, words in (("awaiting_input", "has a question"), ("cancelled", "was stopped"), ("completed", "without an answer")):
            with self.subTest(status), self.assertRaisesRegex(script.ApiError, words):
                self.go((200, RUNNING), (200, {**RUNNING, "status": status, "result": None}))

    def test_a_run_that_is_no_longer_wanted_ends_quietly(self):
        self.assertIsNone(self.go((200, RUNNING), is_wanted=lambda: False))


class AskTest(unittest.TestCase):
    def setUp(self):
        script.State.key, script.State.task, script.State.source = "key", "task", "Answer"
        script.State.is_running, script.State.every, script.State.next_at = False, 0, 0.0
        self.starts = []
        self.addCleanup(setattr, script.threading, "Thread", threading.Thread)
        script.threading.Thread = lambda **options: MagicMock(start=lambda: self.starts.append(options))
        script.obs.reset_mock()

    def test_a_double_press_starts_one_task(self):
        script.ask()
        script.ask()
        self.assertEqual(len(self.starts), 1)

    def test_nothing_starts_without_a_key(self):
        script.State.key = " "
        script.ask()
        self.assertEqual(self.starts, [])

    def test_an_error_leaves_the_text_on_screen(self):
        script.ask()
        script.State.answers.put((script.State.run_id, None, "No credits left"))
        script.tick()
        script.obs.obs_source_update.assert_not_called()
        self.assertFalse(script.State.is_running)

    def test_it_asks_again_only_after_a_first_time(self):
        script.State.every = 5
        script.tick()
        self.assertEqual(self.starts, [])
        script.ask()
        script.State.answers.put((script.State.run_id, "33.1", None))
        script.tick()
        script.obs.obs_source_update.assert_called_once()
        self.assertEqual(len(self.starts), 1)
        script.State.next_at -= 5 * 60
        script.tick()
        self.assertEqual(len(self.starts), 2)


if __name__ == "__main__":
    unittest.main()
