# How it works

> **Simulation only.** This is not a medical device and has never been connected to a real robot.

**Contents:** [The way of a command](#the-way-of-a-command) · [The five checks](#the-five-checks) · [Paths](#paths) · [Stopping and going on](#stopping-and-going-on) · [Live control](#live-control) · [Seeing with the arm's camera](#seeing-with-the-arms-camera) · [Several steps](#several-steps-in-one-sentence) · [Answers](#answers) · [The picture](#what-you-see-and-what-is-measured) · [Code map](#code-map)

## The way of a command

```mermaid
flowchart TB
    T["Typed or spoken<br>(speech: Whisper on the CPU)"] --> W{"Stop word?<br>4 languages"}
    W -- yes --> K["Stop latch"]
    W -- no --> E["French, Spanish and Hindi to plain English,<br>cut into single steps"] --> Q{"Question?"}
    Q -- yes --> ANS["Answer from<br>measured facts"]
    Q -- no --> F{"Every word<br>known?"}
    F -- yes --> C{"Safety checker<br>plain Python"}
    F -- no --> L["Language model"]
    L -- valid JSON --> C
    L -- invalid or missing --> R["Rule-based parser"] --> C
    C -- execute --> P["Checked path"] --> A["MuJoCo arm"]
    C -- ask --> U["Question to you"]
    C -- refuse --> X["The reason"]
```

Stopping has its own short way, past the language model and past the checker:

```mermaid
flowchart LR
    W["Stop word"] --> K["Stop latch"]
    H["Webcam: open palm"] --> K
    B["Stop button or Esc"] --> K
    G["Runtime guard:<br>measured distance"] --> K
    K == every 2 ms ==> A["MuJoCo arm"]
```

**The language model fills in a form.** The form is a strict JSON format with a short list of actions ([`commands.py`](../safe_arm/commands.py)). It has no field for joint angles, speed or force, so the model cannot even express direct control. Its file imports nothing that can move the robot, and a test enforces that. If the reply is invalid, or the model is missing, a rule-based parser takes over, and the page says so.

**When the model is used.** A plain sentence such as "draw a star", in which every single word is known, is read by fixed patterns and starts at once. Any other wording goes to the model. In the training lab every sentence goes to the model, so the evaluation measures the model and not the patterns. Details on the page always shows who read the sentence.

**Other languages** are translated into plain English by phrase tables in the code, not by a model. So there is one safety checker and not four. An unknown word is kept as it is, which leads to a question instead of a guess.

## The five checks

[`safety.py`](../safe_arm/safety.py) asks five questions, in this order. The answer is always one of three: do it, ask back, or refuse and say why.

1. **Is the action allowed?** The list is short, and each scene allows only its own part of it.
2. **Does the JSON match the user's own words?** An object, place or number that the user never mentioned is not trusted.
3. **Do the objects and places exist, and is it clear which one is meant?**
4. **Is the target inside the workspace?**
5. **Does the whole arm, with whatever it holds, stay 1.5 cm clear of the forbidden zone along the whole path?** A private copy of the robot goes through every pose, and the distance of every arm part is measured. If the straight route fails, the checker tries a route around.

A drawing, a tune or a pour is a path like any other, so the same check measures it. No skill has a way around it.

## Paths

[`planner.py`](../safe_arm/planner.py) only proposes. It offers several routes for the same job, and does not know which of them is safe. The checker measures each one and takes the first that keeps its distance.

The gripper points straight down for almost every job. That turns the joint angles into a short formula ([`kinematics.py`](../safe_arm/kinematics.py)): it is instant and always gives the same answer.

## Stopping and going on

Four things stop the robot without the language model: the button, a stop word, an open palm, and the runtime guard. Losing the camera while palm stop is on also stops it. The latch ([`stop.py`](../safe_arm/stop.py)) is the first thing every physics step looks at, so a stop takes effect within 2 ms of simulated time.

**The runtime guard** measures the real distance to the zone a hundred times a second. The plan promises 15 mm, the guard stops at 5 mm. It covers what a plan cannot know, such as a motor that lags behind or a thing that falls out of the hand.

**Going on is always deliberate.** It takes a long press, or a thumbs up that begins after the stop and is held for one second. It is refused while a palm is visible, never continues the old motion, and cancels any command given before the stop. After that nothing moves until you point or give a new command.

## Live control

Your hand only gives a point to aim at. A hundred times a second a filter ([`live.py`](../safe_arm/live.py)) tries the next small step on a private copy of the arm and measures its distance to the zone. A step that comes too close is not made. The arm slides along the edge instead.

Grabbing and putting down always use a full plan from the safety checker. The aim locks onto the nearest object, a label says what a pinch will do, and a short practice teaches each move.

## Seeing with the arm's camera

With the eye button the robot no longer gets positions from the simulator. It moves a simulated depth camera over the table and works only with what it finds, in pictures with noise and missing pixels ([`eye.py`](../safe_arm/eye.py)).

The idea is called *analysis by synthesis*. The robot draws what it would see if its guess were right, compares that with the real picture, and corrects the guess until both agree. If they never agree well enough, it does not report the object.

## Several steps in one sentence

"Put the ruby and the gold bar in the chest, then wave." Plain code cuts the sentence, not the model, because a small model forgets steps or invents them. Every step is rehearsed on the table that the steps before it should leave behind. If the third step cannot work, nothing starts. When its turn comes, each step is checked again on the real table.

## Answers

"Why did you refuse?", "What do you see?" and "How did it go?" are answered by plain code with facts from the simulator and the last safety check ([`talk.py`](../safe_arm/talk.py)). The language model does not write them, so the robot cannot invent a reason.

After a job the robot reports what was measured, not what was planned: "I hit 14 of 14 notes correctly".

## What you see and what is measured

The rooms are photographs, and the robot and the objects are detailed models drawn over the simple shapes that the physics and the checker use. Open Details and tick "Show the shapes the checker measures" to see those shapes on top. The picture lowers its own resolution if the graphics chip cannot keep up.

The [page on the web](https://karandholiya.github.io/safe-robot-arm/) is the same page without the robot program behind it. It plays recordings of the real program, with its real decisions, and says so.

## Code map

| Path | What it does |
|---|---|
| `safe_arm/safety.py` | The safety checker |
| `safe_arm/stop.py` | The stop latch |
| `safe_arm/llm.py`, `rules.py`, `commands.py` | Words to JSON, plain sentences and the fallback, the strict format |
| `safe_arm/languages.py`, `phrases.py`, `talk.py` | French, Spanish and Hindi, the answers and reports |
| `safe_arm/planner.py`, `robot.py`, `kinematics.py` | Paths, motion, joint angles |
| `safe_arm/skills.py`, `drawing.py`, `music.py`, `watch.py` | Drawing, music, pouring, wiping, and measuring what really happened |
| `safe_arm/live.py`, `hand.py`, `palm.py` | Live control and its safety filter, hand gestures, webcam |
| `safe_arm/voice.py` | Microphone |
| `safe_arm/eye.py` | The arm's depth camera: finds the objects in a picture |
| `safe_arm/steps.py`, `pipeline.py` | Several steps in one sentence, their rehearsal, and the way from words to motion |
| `safe_arm/system.py`, `steering.py`, `page.py`, `app.py` | Everything running together, live control for the page, what the page shows, the web server |
| `safe_arm/recorder.py` | The record of a session |
| `safe_arm/worlds.py`, `scene.py` | The nine scenes and their missions, the simulated world |
| `safe_arm/web/` | The page: `app.js` starts it, `view.js` and `stage.js` draw the 3D view, `commands.js`, `mission.js`, `coach.js`, `details.js` and `chart.js` are its parts |
| `web_demo/` | Records the scenes and builds the page for the web |
| `eval/` | The 100 commands, the 96 sentences in other languages, runner, replay and charts |
| `scripts/`, `results/` | All other measurements, and what they found |
