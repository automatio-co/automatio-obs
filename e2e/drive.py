"""Works through the script over the WebSocket of OBS, as a hotkey does, and takes pictures of the window."""

import logging
import subprocess
import time

import obsws_python

logging.disable()  # the refused connections while OBS starts


def shot(name):
    subprocess.run(["import", "-window", "root", f"pictures/{name}.png"], check=True)


def until(what, check, seconds=30):
    for _ in range(seconds * 2):
        value = check()
        if value:
            print("ok:", what, flush=True)
            return value
        time.sleep(0.5)
    shot("failed")
    raise SystemExit(f"Not seen: {what}")


def connect():
    try:
        return obsws_python.ReqClient(host="127.0.0.1", port=4455, password="", timeout=5)
    except (OSError, obsws_python.error.OBSSDKError, obsws_python.error.OBSSDKTimeoutError):
        return None


client = until("OBS is open", connect, 60)
time.sleep(5)
client.create_scene("Show")
client.set_current_program_scene("Show")
font = {"face": "DejaVu Sans", "size": 48, "style": "Bold"}
client.create_input(
    "Show", "Answer", "text_ft2_source_v2", {"text": "Waiting for the agent", "font": font, "custom_width": 1100, "word_wrap": True}, True
)
item = client.get_scene_item_id("Show", "Answer").scene_item_id
client.set_scene_item_transform("Show", item, {"positionX": 90, "positionY": 540})
until("the hotkey is there", lambda: "automatio.ask" in client.get_hot_key_list().hotkeys)
subprocess.run(["bash", "-c", "xdotool search --name '^OBS ' windowsize 1360 830 windowmove 0 0"], check=False)
time.sleep(2)
client.set_scene_item_locked("Show", item, True)
shot("1-before")
client.trigger_hot_key_by_name("automatio.ask", None)
until("the answer", lambda: client.get_input_settings("Answer").input_settings["text"].startswith("OBS Studio 33.1"))
time.sleep(2)
shot("2-answer")
