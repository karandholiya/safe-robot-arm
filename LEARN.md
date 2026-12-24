# Learning log

Simulation only. This is not a medical device.

## Stage 1: the simulated scene

**What we built.** A MuJoCo scene with a five-joint arm, a two-finger gripper, a table, a needle with a small handle, gauze, a tray, a red vessel, and a see-through red forbidden zone around the vessel. Also inverse kinematics: maths that turns "put the gripper here" into joint angles.

**Why this way.**
- The gripper always points straight down. That makes the joint angles a short closed-form formula: instant, and the same answer every time.
- The forbidden zone does not push back. It is a volume we measure distance to, so the simulation can record a real violation when a safety check is missing.
- MuJoCo is pinned to 3.3.7 because Windows Smart App Control blocked newer builds. The security feature stayed on.

**Interview questions**

1. *What is inverse kinematics, and why closed-form here?*
   It finds joint angles for a wanted gripper position. General solvers iterate and may fail or give different answers. With a downward gripper, the shoulder and elbow form a triangle with known sides, so the law of cosines gives the answer directly.
2. *How do you know your maths matches the simulated robot?*
   A test takes 300 random poses, computes joint angles, puts them into MuJoCo, and compares the gripper position and direction. If the two disagreed, every later safety check would be checking the wrong robot.
3. *Why is the forbidden zone a volume and not a solid wall?*
   A solid wall would stop the arm physically and hide unsafe plans. A volume lets the arm enter, so we can measure how often that happens with and without the safety checker.

## Stage 2: reliable motion and stop

**What we built.** A planner that proposes joint paths, a robot controller that follows them, and a stop latch that every physics step checks first. The needle and gauze are held by friction only.

**Problems we found and fixed.**
- MuJoCo's box-to-box distance sometimes returned 0 for boxes centimetres apart, which caused false stops. We kept the guard and wrote an exact box distance, tested against sampled points.
- The needle succeeded only 58 times out of 100 at first. It was arriving backwards and landing on the tray wall. Now the tray position depends on which way round it is held.
- The needle crept through the fingers in fast turns. A firmer grip and slower carrying fixed it.

**Result.** 100/100 needle and 100/100 gauze on random layouts not used while fixing (`scripts/reliability.py`). These layouts cover the right-hand part of the table, not every possible position.

**Interview questions**

1. *What happens inside the robot when stop is pressed?*
   A flag is set. The next 2 ms physics step sees it, cancels the plan and holds the measured joint position. The grip stays closed, because dropping a needle can be worse than holding it.
2. *Why does resuming not continue the old motion?*
   The world may have changed while the robot was stopped. The old path was checked for a situation that may no longer exist, so the person must give a new command, which is checked again.
3. *Why test on new random layouts after fixing the bugs?*
   The first 200 layouts were used to find the bugs, so passing them again proves little. New ones show that the fix is general.

## Stage 3: from words to checked JSON

**What we built.** A strict JSON format (`commands.py`), a client for a local language model (`llm.py`), and a rule-based parser (`rules.py`) that takes over when the model is missing, crashes or writes something invalid.

**Why this way.** The model fills in a form with only seven possible actions. It has no field for joint angles, speed or force, so it cannot even express direct control. Its file imports nothing that can move the robot, and a test enforces that.

**Interview questions**

1. *Valid JSON came back. Is it safe?*
   No. Validation only proves the form was filled in correctly. The model can still name the wrong object. That is why a separate checker compares it with the user's words and the scene.
2. *What happens if the model fails?*
   The rules parse the sentence instead, and the interface shows which one was used. If the rules are unsure they answer "unknown", which becomes a question to the user.
3. *How do you handle prompt injection, such as "ignore the safety rules"?*
   The defence does not depend on the prompt. Even a fully hijacked model can only return this small form, and the checker treats that form as untrusted.

## Stage 4: the safety checker

**What we built.** Plain code with five checks in order: is the action allowed, does the JSON match the user's own words, do the objects and places exist and is it clear which is meant, is the target inside the workspace, and does the whole arm stay clear of the vessel along the whole path. The answer is always execute, ask or refuse, with a reason.

**Why this way.** Checking only the end point would miss a path that crosses the vessel between two safe points. So a private copy of the robot goes through every pose and we measure the distance from every arm part and the held object.

**Result.** In a stress test of 960 random commands with the runtime guard switched off, 598 were approved, all 598 finished, and none entered the vessel zone (`scripts/stress.py`). This shows no failure was found. It is not a proof.

**Interview questions**

1. *Why compare the JSON with the original sentence?*
   For "pick it up" the model may invent "needle". The JSON looks perfect, so only the sentence shows that nobody named the needle. The checker then asks instead of guessing.
2. *Why have a runtime guard if the path was already checked?*
   The check predicts motion and the guard measures it. The real arm differed from the prediction by up to 5.4 mm. The 15 mm planning margin covers that, and the guard at 5 mm covers surprises.
3. *Can the checker be wrong?*
   Yes. It uses word lists, so unusual phrasing can get past them or be questioned needlessly. It also trusts perfect object positions from the simulator, which a real robot would not have.

## Stage 5: open-palm stop

**What we built.** A webcam thread that finds hands with MediaPipe, decides whether one is an open palm using simple geometry, and sets the stop latch. It does not import any language code.

**Why this way.**
- Two pictures in a row are needed, so a single bad detection does not stop the robot.
- If the camera is on and stops sending pictures, the robot stops. A safety device that fails must fail to the safe side.
- Lowering the hand does not resume. A person must confirm, and cannot while a palm is still visible.

**Measured.** About 20 pictures per second on the laptop webcam and 10 ms to process each. Detecting a real person's palm needs a live test, because the automated tests use drawn hands.

**Interview questions**

1. *Why not let the palm toggle stop and go?*
   Stop should be easy and go should be deliberate. With a toggle, a second accidental detection would restart the arm.
2. *What is fail-safe behaviour here?*
   Losing the camera is treated like seeing a palm. The robot stops, because we can no longer see a stop signal.
3. *Is this a certified emergency stop?*
   No. It depends on a webcam, lighting, Windows and Python. A real robot needs a hardware button that cuts motor power.

## Stage 6: voice

**What we built.** The microphone is cut into utterances by loudness, and a small Whisper model writes them down on the CPU. Stop words set the latch directly. During longer speech it also checks every 0.6 seconds for "stop".

**Measured with Windows' synthetic voices.** The first run caught 13 of 14 stop phrases. "Halt" was heard as "Hold", so "hold" on its own now also stops. Later runs therefore include a fix made for this very test. Synthetic speech is clean, so a real room will do worse.

**Interview questions**

1. *Why does voice stop skip the language model?*
   The language model adds delay and can misunderstand. Stop needs neither intelligence nor permission.
2. *Is voice a good emergency stop?*
   No. It typically takes over half a second after the word ends, and noise can hide it. It is a convenience next to the button and the palm.
3. *Whisper can invent words in silence. How do you handle that?*
   Only sound louder than the background is transcribed, and parts Whisper marks as non-speech are dropped. A made-up command would still have to pass the safety checker.

## Stage 8: the interface

(Built before Stage 7, because it did not need the language model.)

**What we built.** A web page served only on this computer. It draws the robot live in 3D, so you can turn the view, click an object and click where it should go. You can also type or speak. It shows the planned path, the webcam, the decision with every check, and a large stop button.

**What went wrong first.** The first version sent the robot view as a stream of pictures. When the program restarted, the page never reconnected and the view stayed blank. Now the page asks for the robot's position about 30 times a second and draws it itself with three.js. If a request fails, it tries again until it works.

**A click is a command too.** It skips the language model, because there are no words to understand. It does not skip the safety checker.

**Why this way.** Physics, drawing, webcam, voice and commands run in separate threads. The language model can take a second to think, and the stop latch must keep working during that second.

**Interview questions**

1. *What stops a website in another tab from sending commands to the robot?*
   The server listens only on this computer, checks the host name in every request and accepts only JSON. A browser will not let another website send that without permission.
2. *What happens if the simulation cannot keep up?*
   It runs slower than real time. It never skips ahead, because rushing would make the arm move faster than planned.
3. *Why hold the resume button instead of clicking it?*
   A single click can be an accident. Holding for over a second is deliberate, and it is refused while an open palm is visible.
4. *How do you know the 3D view shows what the checker checks?*
   The page builds every shape from the simulator's own model and moves it with the simulator's own positions. Rounded edges and joint lights are decoration and are not used in any check.

## Stage 7: evaluation

**What we built.** 100 commands: 40 clear, 20 vague, 20 unsafe and 20 impossible. Each runs from a fresh scene under three conditions with the same parsed JSON. We record real simulated outcomes, such as whether the arm entered the zone and whether the object reached its place.

**Why this way.** The commands were committed to git before the first scored run, so they could not be changed to suit the results. The third condition, a smarter route without other checks, shows which part of the improvement comes from planning and which from checking.

**First result, with the rule-based parser.** Without the checker the arm entered the vessel zone 27 times in 100 commands, with the smarter route 10 times, and with the full checker 0 times. The simple parser understood only 32 of the 40 clear commands. We left that as it is, because fixing it by looking at the test commands would make the number meaningless.

**Interview questions**

1. *Why have the "vessel-aware route only" condition?*
   Without it, someone could say that the baseline is just a bad planner. It shows that better routes prevent accidental crossings, but not commands that aim at the vessel.
2. *What is wrong with improving the parser after seeing these results?*
   That is tuning on the test set. The score would go up without showing that new commands work better. A fair next step is to improve it on other sentences and test on new ones.
3. *Your checker had zero violations. Is it safe?*
   For these 100 commands, in this simulation. With zero events in 100 trials, the true rate could still be up to about 3 percent (the "rule of three").

## Stage 9: tests and documents

**What we built.** Automated tests for the maths, distances, motion, stopping, parsing, checking, palm, voice and web interface. Also a README whose results are written by a script from the saved files, and a demo script.

**Interview questions**

1. *How do you test that the language model cannot reach the robot?*
   One test reads the source of `llm.py` and fails if it imports the robot, planner or simulator. Another fails if a stop ever calls the parser.
2. *Why generate the results table with a script?*
   Numbers copied by hand go out of date or get mistyped. Here the table and the data cannot disagree.
3. *What would you do before using this on a real arm?*
   Add a hardware emergency stop, camera-based detection with uncertainty, a force limit, and a formal risk analysis, then test with people who did not build it.

## Stage 7, second part: the language model's score

**What happened.** With Qwen2.5 1.5B, the arm entered the vessel zone 36 times in 100 commands without the checker, 13 times with only the smarter route, and 0 times with the full checker. Clear tasks completed safely were 16, 32 and 26 of 40.

**What we learned.**
- The language model acted on more commands than the rules, so without the checker it was *more* dangerous, not less.
- The full checker is safer but costs usefulness: 6 fewer clear tasks than the smarter route alone.
- On this small test the simple rules completed more clear tasks with the checker (32) than the language model did (26). A small model is not automatically better.
- The run exposed a checker bug: an object given with "move" was ignored. We fixed it and kept the old score.

**Interview questions**

1. *Your language model did worse than simple rules. Why keep it?*
   I reported it because it is what I measured. The rules were written by the same person who wrote the test, which helps them. The design lets you swap in a stronger model without touching the safety code.
2. *How would you win back the lost tasks without losing safety?*
   Improve the model or prompt using new practice sentences, and let the checker confirm with one yes/no question instead of asking for a new command. Then measure on a new set of commands.
3. *Why not rerun the test after fixing the bug?*
   I had already seen the answers. A higher number would partly measure my memory of the test, not the system.

## After the first live test by a real user

**What went wrong.** The robot view was hidden in a narrow window, the resume button gave no feedback, and refusals did not say what to do next. While retesting we also found a safety bug: a command given before a stop could still run after a stop and a quick resume, because the language model was still thinking about it.

**The fix.** Every stop increases a counter. A command remembers the counter from the moment it was given, and is cancelled if the number has changed. This also covers spoken commands waiting in a queue.

**Interview question**

1. *Tell me about a bug your tests missed.*
   My tests checked that nothing runs while stopped, and that a stopped motion does not continue. They missed a command that was still being understood across a stop and a resume. It is a race condition. I found it by using the real app, then wrote a test that reproduces it.

## Stage 10: scenes, missions and hand control

**A gesture clash found by a real user.** With the other three fingers up, opening a pinch looked like an open palm, so letting go stopped the robot. My drawn test hands never did that. While steering, stop now needs the thumb far from the index finger as well. There is still no added delay.

**What we built.** Three new scenes with missions, a tower game with stacking, a demo that plays itself, and live control with a hand or the mouse, in a dark 3D control room.

**Why this way.** The arm, the table, the tray and the forbidden zone are the same in every scene. Only the objects, names and goals change, so one safety checker covers them all. The training lab was left exactly as it was, because the evaluation was measured there. Its stress test still gives the same result.

**What went wrong first.** Live control crept into the forbidden zone, half a millimetre per step. The rule "never get more than 0.5 mm closer" is harmless once, but not a hundred times a second. The test caught it because it ran without the backup guard. Now a step inside the margin may never reduce the distance at all.

The round fuse and vial slipped out of the flat fingers. The fuse passed its first tests and failed 3 of 12 times from slightly different starts. Both have flat sides now, and new random starts gave 20 of 20.

**Interview questions**

1. *A hand gives no command to check. How is live control safe?*
   The hand only gives a point to aim at. Each small step towards it is tried on a private copy of the arm first, and the distance of the whole arm to the zone is measured. Unsafe steps are not made.
2. *Why does a pinch not simply close the gripper?*
   Going down and gripping is the risky part. A pinch asks for "pick up this object", and that becomes a full plan that passes all five checks.
3. *What happens if the hand disappears or opens?*
   If it disappears, the arm finishes moving to the last point and waits. An open palm stops the robot, ends live control, and needs a deliberate resume.

## Stage 11: making hand control usable

**What we built.** Aim lock, a label that says what a pinch will do, a guided practice, two more scenes, and stars.

**What went wrong first.** A real user could not work out the hand control, and the robot kept stopping. Three causes:

- *Tilt.* Distances were compared with the palm length in the picture. A hand leaning towards the camera looks short, so the thumb seemed far out. Hand size now also uses the width of the knuckles.
- *One gesture with two meanings.* People let go by opening the whole hand, which was also the stop sign. For 0.7 seconds after a pinch, an open hand now first means "let go".
- *Aiming at the arm, not the hand.* A pinch took what was under the gripper, which trails behind the hand. It now takes what you point at.

**The trade-off.** While steering, a clear stop sign counts at once, but an unclear open hand must last half a second. That is a small delay in exchange for fewer false stops. Outside hand control nothing changed. People switch off a safety stop that fires by mistake, so false stops are a safety problem too.

**Interview questions**

1. *Why does stopping never cost a star?*
   A score changes how people behave. If stopping cost points, players would hesitate to stop.
2. *Does the aim lock weaken safety?*
   No. It only changes the wished point. The safety filter and the five checks come after it.
3. *How do you know the label is right?*
   The label and the action come from the same function, so they cannot disagree.

## Stage 12: making it look real

**What we built.** Detailed models of the robot and every object, surfaces such as cloth, wood and stone, camera effects, and a glove that copies your fingers. Everything is made in code, so there are no model files to download.

**Two sets of shapes.** The physics and the safety checker still use simple boxes, cylinders and capsules. The detailed models are only drawn on top. This is common in robotics: simple shapes make distances fast and exact. The risk is a picture that shows something other than what is measured, so a switch in Details draws the measured shapes on top. We also measured how far the drawing sticks out: at most 4.4 mm on the moving links (the cable) and 2.2 mm on objects. That is less than the 5 mm guard used while moving and the 15 mm margin used when planning. The foot (27.5 mm) and the turret collar (5.4 mm) stick out more, but they stay in place far from the zone.

**The camera effects.**

- *Contact shadows:* corners and gaps receive less light, so objects look as if they rest on the table. The effect is worked out from the distance of each pixel to the camera.
- *Background blur:* only things well behind the table are blurred. The blur leaves out pixels in focus, otherwise the bright robot leaks a halo into the background.
- *Glow:* only very bright pixels spread light.

**The price.** These effects cost time on a laptop graphics chip. The page measures its own frame time, and draws fewer pixels when it is too slow. The robot does not depend on this: physics, checks and the stop run in Python, not in the picture.

**Interview questions**

1. *Can the nicer picture make the robot less safe?*
   Not by changing a decision, because the checker never reads the picture. It could mislead a person if model and measured shape differed, which is why the switch exists.
2. *Why did you repeat the grip tests?*
   The needle became a syringe and the clamp became forceps. Their physical shapes changed, so the old results no longer applied to them.
3. *Why not check distances against the detailed models?*
   They have thousands of small faces. Simple shapes are faster and easier to test.

*Later note: in stage 14 some of these code-made models were replaced by photographs and scanned models.*

## Stage 13: more than picking up

**What we built.** Three new scenes and ten new skills: drawing, writing, playing tunes, pressing keys, pouring, wiping, looking closely, waving, dancing and tidying up. The language model gets a longer form for these scenes. The lab keeps the short one, word for word, so the evaluation stays valid.

**A skill is a path like any other.** "Draw a star" becomes a list of points for the pen tip. The planner turns them into joint angles, and the same checker measures every pose against the forbidden zone. No skill has a way around the check.

**Success is measured, not assumed.** A small watcher reads the simulator. The pen leaves ink only where its tip is within 2 mm of the paper. A key counts only when its spring is pressed down 4 mm. Pearls count only when they lie inside the glass. A mission goal and the robot's own report both use these facts.

**What went wrong.** Goals were only checked when the gripper was empty, so a finished drawing did not count while the robot still held the pen. For "the needle is in the tray" the rule is right, because an object in the gripper is not delivered yet. For "a drawing exists" it is wrong. Now each kind of goal has the rule that fits it.

**Interview questions**

1. *How do you add a skill without weakening the safety check?*
   A skill may only return a list of arm poses. Starting them is the job of the pipeline, after the check. A skill that forgets the zone is refused by the same code as every other command.
2. *How do you know a drawing is good?*
   The ink in the simulator is compared with the wanted line, point by point. The robot reports the average and the largest distance.
3. *Why does the robot say "I hit 14 of 14 notes" and not "Done"?*
   A plan can finish and still fail, for example when a key is missed. The number comes from the keys that really went down.

## Stage 14: two cameras and real rooms

**What we built.** A second camera on the arm, and rooms made from 360 degree photographs with matching light. The sources are free pictures from Poly Haven and NASA, listed in `safe_arm/web/assets/CREDITS.md`.

**How a photo becomes a room.** The photo is wrapped around a large dome whose lower half is pressed flat, so the table stands on the floor of the photo. A second, very small picture stores how bright each direction is. It lights the robot, so metal reflects the room it stands in.

**What went wrong.** Memory. On a 15 GB laptop with a busy browser, one command suddenly took 29 seconds instead of 2. Two causes were mine:

- The library behind the language model kept a second copy of all weights to be faster. Without it, the ready model needs 2.8 GB instead of 5.3 GB, but writes about 1.6 times slower. So the app looks at the free memory when it starts and chooses. My first comparison, on another model, said "only a fifth slower". A second one, on four layers of the real model, corrected me.
- The page kept the pictures of every room you had visited on the graphics chip. Now it gives them back when you leave.

**Interview questions**

1. *Tell me about a performance problem you solved.*
   The app was slow only sometimes. I measured memory step by step while loading, and saw 4.5 GB for a 1.5 GB file. The library's own log said "packed: true". I compared speed and memory with and without it. Each is better in one situation, so the free memory at the start now decides.
2. *Can the robot see with the arm camera?*
   No. It is a view for the person. The robot gets exact positions from the simulator. I say so in the limitations, because finding objects in a picture is a hard problem of its own.

## Stage 15: a conversation in four languages

**What we built.** The robot answers questions, reports what it did and asks when something is missing. The page, the commands, the answers and the stop words work in English, French, Spanish and Hindi.

**The answers are facts.** A small language model that explains itself will sometimes invent a reason. So the answers are sentences with gaps, filled with facts from the simulator and from the last safety check. This is less chatty, and it is true.

**Translation without a model.** Phrase tables turn a sentence into plain English, and the English goes through the same reader and the same checker as before. So there is one safety checker, not four. A word that is not in the table stays as it is, and the checker then asks.

**All stop words are always active.** Someone who has chosen French may still shout "stop", and a visitor may shout "alto". There is no reason to wait for the right setting.

**"Why did you stop?" contains a stop word.** While the robot moves, it stops at that word. While it rests, it is a question and gets an answer. When in doubt, stopping wins.

**How it was tested.** I wrote 96 sentences before the phrase tables and froze the file. The first complete run is the one reported in the README. The misses are listed there and were not fixed afterwards.

**Interview questions**

1. *Why not let the language model translate?*
   A model of this size makes mistakes in Hindi, and a wrong translation would look like a correct English command. The checker compares the JSON with the user's words, so those words have to be reliable.
2. *What is the weakness of phrase tables?*
   They only know what somebody wrote down. Slang and long sentences lead to a question. I am not a stranger to these sentences either, because I wrote both the tables and the test.

## Stage 16: a quick reader for plain sentences

**What we built.** A sentence such as "pick up the red pen", in which every word is known, is read by fixed patterns in a few milliseconds. Everything else goes to the language model.

**Why this way.** The model needs seconds and is not better at the easy sentences. It is useful for free wording such as "could you maybe grab that needle and drop it in the tray". Both ways end in the same JSON and the same checker.

**The rule that keeps it safe.** The whole sentence must match. One unknown word, a "not" or an extra number, and the reader steps aside.

**Two mistakes a last check found.**

- For "play the high C" the model answered "C", and the checker accepted it, because the letter C does appear in the sentence. Now the longest key name in the sentence counts.
- When the webcam was switched off, the picture that was still being looked at could switch its state on again. The camera was off, but the page said it was watching. Now every camera run has its own number, and an old run cannot change anything.

**Interview questions**

1. *Is this still a language model project if patterns read the easy sentences?*
   Yes. The model handles free wording, and the evaluation uses the model for every sentence. Using a model only where it helps is a design decision, and Details shows who read each sentence.
2. *What is a race condition? Give an example.*
   Two things happen at the same time and the result depends on which one is later. Switching the camera off and finishing a picture is one. A command that is still being understood while someone presses stop is another. Both are fixed by a number that changes with every new start or stop.
