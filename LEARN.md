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
