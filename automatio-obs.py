"""Automatio for OBS Studio: an AI agent's answer in a text source."""

import json
import os
import queue
import re
import threading
import time
import urllib.error
import urllib.request
import uuid

import obspython as obs

BASE_URL = "https://automatio.ai"
KEYS_URL = f"{BASE_URL}/integrations?tab=api-keys"
PASSING = {429, 500, 502, 503, 504}
LONGEST_RUN_SECONDS = 3 * 60 * 60

DESCRIPTION = f"""<h2>Automatio</h2>
An AI agent looks something up on the web, and its answer appears in a text source of your scene.<br><br>
1. Make a free account and an API key at <a href="{KEYS_URL}">automatio.ai</a>, with <b>Agent runs</b> ticked.
<b>Max credits per job</b> limits what one task can spend.<br>
2. Add a text source to a scene and choose it here.<br>
3. Write the task and press <b>Ask now</b>, or set a hotkey for "Automatio: ask now" in Settings, Hotkeys.<br><br>
A task takes from ten seconds to many minutes and uses credits. An AI writes the answer: read it before it goes on air."""


class ApiError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.is_passing = status is None or status in PASSING


def call(key, path, body=None):
    # The variable exists for the tests, which run against a stand-in on this computer.
    request = urllib.request.Request(
        os.environ.get("AUTOMATIO_API_URL", BASE_URL) + path,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "automatio-obs"},
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        try:
            answer = json.load(error)
        except ValueError:
            answer = {}
        said = str(answer.get("error") or f"Automatio answered with status {error.code}")
        action = (answer.get("remedy") or {}).get("action")
        raise ApiError(f"{said.rstrip('.')}. {action}" if action else said, error.code) from None
    except (OSError, ValueError):
        raise ApiError("Could not reach Automatio") from None


# An agent can begin with a remark about its work. This line separates that from the answer.
LINE = re.compile(r"^[ \t*`]*={3,}[ \t]*TEXT[ \t]*={3,}[ \t*`]*\r?$", re.M | re.I)


def text_only(answer):
    """The answer without a remark before it. An answer without the line counts as a whole."""
    before, *after = LINE.split(answer, maxsplit=1)
    return "".join(after).strip() or before.strip()


def goal(task, words):
    limit = f", in at most {words} words" if words else ""
    return f"{task.strip()}\n\nThe answer is shown on screen in a video. Give only the answer, as plain text without Markdown and without links{limit}. Write a line that holds only === TEXT === directly before the answer: what stands above that line is not shown."


def run(key, text, is_wanted, pause=time.sleep):
    """Starts the task, waits for it and returns the answer. The same id never starts a second task."""
    request_id = str(uuid.uuid4())
    for attempt in range(3):
        try:
            task = call(key, "/api/v1/agent", {"goal": text, "idempotencyKey": request_id})
            break
        except ApiError as error:
            if attempt == 2 or not error.is_passing:
                raise
            pause(3)
    started = time.monotonic()
    while task["status"] == "running":
        age = time.monotonic() - started
        if age > LONGEST_RUN_SECONDS:
            raise ApiError("No answer after 3 hours. Look at the task on automatio.ai")
        pause(3 if age < 60 else 10)
        if not is_wanted():
            return None
        try:
            task = call(key, f"/api/v1/agent/{task['jobId']}")
        except ApiError as error:
            if not error.is_passing:
                raise
    if task["status"] == "awaiting_input":
        raise ApiError("The agent has a question. Answer it on automatio.ai")
    if task["status"] == "cancelled":
        raise ApiError("The task was stopped")
    answer = text_only(task.get("result") or "")
    if task["status"] != "completed" or not answer:
        raise ApiError(answer or task.get("resultWithheld") or "The task ended without an answer")
    return answer


class State:
    key = ""
    task = ""
    source = ""
    words = 20
    every = 0
    next_at = 0.0
    run_id = 0
    is_running = False
    hotkey = None
    answers = queue.Queue()


def show(text):
    """Puts the text in the source. Only called on the thread of OBS."""
    source = obs.obs_get_source_by_name(State.source)
    if source is None:
        obs.script_log(obs.LOG_WARNING, f"There is no source with the name '{State.source}'")
        return
    settings = obs.obs_data_create()
    obs.obs_data_set_string(settings, "text", text)
    obs.obs_source_update(source, settings)
    obs.obs_data_release(settings)
    obs.obs_source_release(source)


def ask():
    if State.is_running:
        obs.script_log(obs.LOG_INFO, "The agent is still working on the last task")
        return
    missing = [name for name, value in (("API key", State.key), ("task", State.task), ("text source", State.source)) if not value.strip()]
    if missing:
        obs.script_log(obs.LOG_WARNING, f"Not started: set the {' and the '.join(missing)} first")
        return
    State.is_running = True
    State.run_id += 1
    run_id, key, text = State.run_id, State.key.strip(), goal(State.task, State.words)

    def work():
        try:
            answer = run(key, text, lambda: State.run_id == run_id)
            State.answers.put((run_id, answer, None))
        except Exception as error:  # noqa: BLE001 (a thread that dies silently would block the script for good)
            State.answers.put((run_id, None, str(error)))

    threading.Thread(target=work, daemon=True).start()
    obs.script_log(obs.LOG_INFO, "The agent is working")


def tick():
    """Every half second on the thread of OBS: shows a finished answer, and starts the next task when it is time."""
    try:
        run_id, answer, error = State.answers.get_nowait()
    except queue.Empty:
        run_id = None
    if run_id is not None and run_id == State.run_id:
        State.is_running = False
        State.next_at = time.monotonic() + State.every * 60
        if error:
            # The old answer stays on screen: viewers never see an error message.
            obs.script_log(obs.LOG_WARNING, f"No answer: {error}")
        elif answer:
            show(answer)
            obs.script_log(obs.LOG_INFO, "The answer is in the text source")
    if State.every and State.next_at and not State.is_running and time.monotonic() >= State.next_at:
        State.next_at = 0.0
        ask()


def on_hotkey(is_pressed):
    if is_pressed:
        ask()


def on_button(_properties, _button):
    ask()
    return False


def script_description():
    return DESCRIPTION


def script_defaults(settings):
    obs.obs_data_set_default_int(settings, "words", State.words)


def script_properties():
    properties = obs.obs_properties_create()
    obs.obs_properties_add_text(properties, "key", "API key", obs.OBS_TEXT_PASSWORD)
    sources = obs.obs_properties_add_list(properties, "source", "Text source", obs.OBS_COMBO_TYPE_EDITABLE, obs.OBS_COMBO_FORMAT_STRING)
    found = obs.obs_enum_sources() or []
    for source in found:
        if obs.obs_source_get_unversioned_id(source) in ("text_gdiplus", "text_ft2_source"):
            name = obs.obs_source_get_name(source)
            obs.obs_property_list_add_string(sources, name, name)
    obs.source_list_release(found)
    obs.obs_properties_add_text(properties, "task", "Task", obs.OBS_TEXT_MULTILINE)
    obs.obs_properties_add_int(properties, "words", "Longest answer in words (0 = no limit)", 0, 500, 1)
    obs.obs_properties_add_int(properties, "every", "Ask again every ... minutes (0 = never)", 0, 1440, 1)
    obs.obs_properties_add_button(properties, "ask", "Ask now", on_button)
    return properties


def script_update(settings):
    State.key = obs.obs_data_get_string(settings, "key")
    State.task = obs.obs_data_get_string(settings, "task")
    State.source = obs.obs_data_get_string(settings, "source")
    State.words = obs.obs_data_get_int(settings, "words")
    State.every = obs.obs_data_get_int(settings, "every")


def script_load(settings):
    State.hotkey = obs.obs_hotkey_register_frontend("automatio.ask", "Automatio: ask now", on_hotkey)
    saved = obs.obs_data_get_array(settings, "hotkey")
    obs.obs_hotkey_load(State.hotkey, saved)
    obs.obs_data_array_release(saved)
    obs.timer_add(tick, 500)


def script_save(settings):
    saved = obs.obs_hotkey_save(State.hotkey)
    obs.obs_data_set_array(settings, "hotkey", saved)
    obs.obs_data_array_release(saved)


def script_unload():
    State.run_id += 1  # a task that is running is no longer wanted here
    obs.timer_remove(tick)
