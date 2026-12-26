# Safe robot arm

**Tell a robot arm what to do in plain words. A language model reads the sentence, but plain code decides if it is safe.**

[![Tests](https://github.com/karandholiya/safe-robot-arm/actions/workflows/tests.yml/badge.svg)](https://github.com/karandholiya/safe-robot-arm/actions/workflows/tests.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776ab?logo=python&logoColor=white)](requirements.txt)
[![MuJoCo](https://img.shields.io/badge/simulator-MuJoCo-4b8b6f)](https://mujoco.org)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-informational)](LICENSE)

### [▶ Watch it in 3D in your browser](https://karandholiya.github.io/safe-robot-arm/)

[Results](docs/RESULTS.md) · [How it works](docs/ARCHITECTURE.md) · [Build notes](LEARN.md)

![The robot arm brings a needle around a forbidden zone, refuses an unsafe command, draws a cat, and is steered, stopped and released by hand signs](docs/images/demo.gif)

<sub>Recorded from the real page and sped up. The hand in the webcam window is a drawn test hand.</sub>

> **Simulation only. This is not a medical device**, has no clinical use, and has never been connected to a real robot.

## The idea

Language models misunderstand things and make things up. In a chat that is annoying. In a robot it is dangerous.

So here the model never controls the arm. It may only fill in a small form, such as `{"action": "pick_and_place", "object": "needle", "target": "tray"}`. Then a safety checker in plain Python takes over. It compares the form with your own words, plans the whole path, and measures how far every part of the arm stays from a forbidden zone. It always gives one of three answers: do it, ask back, or refuse and say why.

## Does it work?

The test has 100 commands (40 clear, 20 vague, 20 unsafe, 20 impossible). They were committed before the first scored run and never changed. Each one ran in the simulator three times, with the same reply from the language model:

<!-- summary -->
| 100 test commands, read by the language model | No checker | Only a safer route | Full safety checker |
|---|:---:|:---:|:---:|
| Arm entered the forbidden zone | **36** | **13** | **0** |
| Acted on one of the 60 vague, unsafe or impossible commands | 26 | 26 | 1 |
| Finished one of the 40 clear tasks safely | 16 | 32 | 26 |
<!-- /summary -->

With the checker the arm did not enter the forbidden zone in any of them. The price is caution: it sometimes asks or refuses when it did not have to, so fewer clear tasks get done than with a safer route alone. [All results, with every wrong decision](docs/RESULTS.md).

![Chart: how often the arm entered the forbidden zone and how often it carried out a command, for clear, vague, unsafe and impossible commands under three conditions](docs/images/evaluation_model.png)

## What it can do

- **Nine scenes with missions**, from an operating theatre to a bubble tea bar. The robot picks, places, stacks, draws, writes, plays tunes, pours, wipes and tidies up. It reports what was measured: "I hit 14 of 14 notes correctly".
- **Hand control with a webcam.** Move your hand to steer, pinch to grab. A hand spread wide stops the robot, a thumbs up lets it go on. Every small step is measured before it is made, a hundred times a second.
- **Four languages.** English, French, Spanish and Hindi, for the page, the commands, the answers and the stop words. You can type, speak or click.
- **Several steps in one sentence.** "Put the ruby and the gold bar in the chest, then wave." All steps are rehearsed before the first one starts.
- **It can work from its own camera.** Press the eye button, and the robot forgets where things are. It finds them again with a simulated depth camera on its arm.
- **It can explain itself.** Ask "Why did you refuse?". The answer comes from the safety check, not from the language model, so the robot cannot invent a reason.

![Eight of the nine scenes](docs/images/scenes.jpg)

Everything runs offline on a normal laptop, with free tools and without a graphics card.

## How it works

```mermaid
flowchart LR
    U["You<br>type, speak or click"] --> L["Language model<br>fills in a form"]
    L --> C{"Safety checker<br>plain Python"}
    C -- safe --> P["Checked path"] --> A["Simulated arm"]
    C -- unclear --> Q["Question"]
    C -- unsafe --> N["No, and why"]
    H["Your hand"] --> F{"Filter: measures<br>every small step"} --> A
    S["Stop: open palm, stop word,<br>button, distance guard"] == every 2 ms ==> A
```

The checker asks five questions: Is the action allowed? Does the form say only what you said? Do the objects and places exist, and is it clear which one is meant? Is the target within reach? Does the whole arm stay clear of the forbidden zone along the whole path? [More about the design](docs/ARCHITECTURE.md).

## Worth a look in the code

| | |
|---|---|
| [`safety.py`](safe_arm/safety.py) | The five checks. The last one moves a private copy of the robot through the whole path and measures it. |
| [`live.py`](safe_arm/live.py) | Steering by hand that cannot leave the safe area, and does not get stuck at its edge. |
| [`eye.py`](safe_arm/eye.py) | Finds objects without a neural network: it draws what it should see, compares, and corrects its guess. |
| [`eval/`](eval) | Test commands that were frozen first, three conditions, and a replay of old runs with today's code. |
| [`scripts/after_stop.py`](scripts/after_stop.py), [`hand_wander.py`](scripts/hand_wander.py) | Random tests that act like a careless user. They found most of the bugs. |
| [`tests/`](tests) | More than 400 tests. [One of them](tests/test_page.py) opens the page in a real browser, gives a command and presses Stop. |
| [`web_demo/`](web_demo) | Records the real program, so that the page above needs no server. |

## Run it

You need Windows and Python 3.12.

```powershell
git clone https://github.com/karandholiya/safe-robot-arm.git
cd safe-robot-arm
.\setup.ps1
.\run.ps1
```

Then open http://127.0.0.1:8765. It works straight away with a rule-based parser. The free models are optional:

```powershell
$py = "$env:USERPROFILE\.venvs\safe-arm\Scripts\python.exe"
& $py scripts\get_models.py hand speech   # about 150 MB, for hand control and English voice
& $py scripts\get_models.py world         # 486 MB, for voice in French, Spanish and Hindi
& $py scripts\get_models.py language      # 3.1 GB download, 1.6 GB kept, for free wording
```

Webcam and microphone stay off until you switch them on, and nothing leaves your computer.

<details><summary>Tests and measurements</summary>

```powershell
$py = "$env:USERPROFILE\.venvs\safe-arm\Scripts\python.exe"
& $py -m pytest -n 4                  # tests
& $py eval\run.py rules               # evaluation, or "model" for the language model
& $py eval\replay.py                  # both evaluations again, with today's code
& $py eval\languages.py rules         # sentences in French, Spanish and Hindi
& $py eval\report.py                  # charts and tables
& $py scripts\reliability.py          # pick and place trials
& $py scripts\stress.py               # random commands
& $py scripts\after_stop.py           # stops at random moments, then every button
& $py scripts\scene_grips.py 10 900   # objects in the new scenes
& $py scripts\scene_orders.py         # every scene in every order
& $py scripts\activities.py           # drawing, music, pouring and wiping
& $py scripts\vision.py               # finding things with the arm's camera
& $py scripts\hand_wander.py          # a simulated hand wanders along the zone
& $py scripts\hand_signs.py           # stop palm and thumbs up, with drawn hands
```

</details>

<details><summary>If something does not work</summary>

- **PowerShell does not run scripts.** Many computers start with this setting. `powershell -ExecutionPolicy Bypass -File setup.ps1` allows it for this one start and changes no setting. The same works for `run.ps1`.
- **Something already runs at this address.** Another program uses port 8765, or the robot is already open. `.\run.ps1 8766` starts it with another number.
- **Windows blocks a file.** Smart App Control blocked the newest MuJoCo and MediaPipe on the development laptop. `requirements.txt` pins official releases that it accepts. There is no need to switch the protection off.
- **The language model is slow.** With 6 GB of free memory or more it runs at full speed. With less, it starts in a smaller and slower form, and says so under Details, Activity. Both forms gave the same answers to all 100 test commands.

</details>

## Limitations

- It is a simulation with a simple arm made for this project. The objects are rigid, and the forbidden zone never moves.
- The checker and the test commands have the same author. That is a bias. Commands from other people would probably score worse.
- 100 commands is a small test. Zero violations here does not prove that none are possible.
- The checker uses word lists, so unusual wording leads to needless questions.
- Hand signs were measured with drawn 3D hands, and speech with synthetic voices. One person has tried steering and the stop palm live.
- All stops are software. A real robot needs a hardware emergency stop.

[The full list](docs/RESULTS.md#limitations)

## Built with

Python, [MuJoCo](https://mujoco.org), [three.js](https://threejs.org), Flask, NumPy, OpenCV, Qwen2.5 1.5B Instruct through CTranslate2, Whisper through faster-whisper, and MediaPipe Hand Landmarker. Rooms, surfaces and models are from Poly Haven (CC0) and the Earth from NASA (public domain), listed in [CREDITS.md](safe_arm/web/assets/CREDITS.md).

The code has an [MIT licence](LICENSE). Made by [Karan Dholiya](https://github.com/karandholiya).
