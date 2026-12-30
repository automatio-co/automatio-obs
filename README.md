# Automatio for OBS Studio

A script that puts an AI agent's answer on screen. You write what you want to know, the agent from [Automatio](https://automatio.ai) looks it up on the web, and the answer appears in a text source of your scene.

![A text source in OBS Studio with the answer of the agent (test data)](docs/answer.png)

Some uses: the score or the schedule of the event you talk about, a fact about your guest, the newest version of the program you show, a headline of the day.

## Install

1. Download `automatio-obs.py` from the [releases](https://github.com/automatio-co/automatio-obs/releases).
2. In OBS Studio open **Tools, Scripts**, press **+** and choose the file.

On Windows and macOS, OBS needs Python: install it from [python.org](https://www.python.org/downloads/) and choose its folder in **Tools, Scripts, Python Settings**. OBS lists the versions it works with there. On Linux it is built in. The script needs no other Python packages.

## Set up

1. Sign up at [automatio.ai](https://automatio.ai). It is free to start: 1,000 credits, no card.
2. Open [Integrations, API Keys](https://automatio.ai/integrations?tab=api-keys) and generate a key with **Agent runs** ticked. **Max credits per job** limits what one task can spend.
3. Paste the key in the script, add a text source to a scene and choose it under **Text source**.
4. Write the task, for example `Find the newest stable version of OBS Studio and its release date`.
5. Press **Ask now**, or set a hotkey for **Automatio: ask now** in **Settings, Hotkeys**.

A task takes from ten seconds to many minutes and costs what it uses. Paid plans start at $18 a month: [prices](https://automatio.ai/pricing).

## Good to know

- **Longest answer in words** keeps the answer short enough for the screen. Set a width and word wrap in the text source.
- **Ask again every ... minutes** repeats the task after the first **Ask now**, until OBS is closed. Each time uses credits. With 0 it never repeats.
- When something goes wrong, the old text stays on screen, and the reason is in the **Script Log**.
- An AI writes the answer, and it can be wrong. Read it before it goes on air.
- The script changes only the text of the source you chose. It sends the task to `https://automatio.ai` and nothing about your stream. [Privacy policy](https://automatio.ai/privacy)
- OBS keeps the key as plain text in the file of your scene collection. Remove it before you give that file to someone.

## Help

Write to [support@automatio.ai](mailto:support@automatio.ai) or open an issue here. The API is described at [automatio.ai/api-docs](https://automatio.ai/api-docs). Tests: `python3 -m unittest discover -s test`, and `e2e/run.sh` asks with the hotkey in the real OBS Studio. MIT license.
