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
