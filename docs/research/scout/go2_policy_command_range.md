# Go2 flat-terrain policy: what command range was it trained on? (for fleet cards 12 and 13)

Question: fleet card 08 shows the Go2 locking in a splayed stance after a pivot of about 2.5 rad in place (zero forward speed, turn rate 0.8 rad/s). Is that command inside what the stock policy saw in training?

## What the Isaac Lab Go2 velocity task trains on
Source: Isaac Lab `main`, `source/isaaclab_tasks/isaaclab_tasks/core/velocity/velocity_env_cfg.py` lines 161 to 171 (BSD-3-Clause, header of `flat_env_cfg.py`), read from raw GitHub on 2026-12-08.

- Command ranges: `lin_vel_x` (-1, 1) m/s, `lin_vel_y` (-1, 1) m/s, `ang_vel_z` (-1, 1) rad/s, `heading` (-pi, pi).
- `heading_command=True`, `rel_heading_envs=1.0`, `heading_control_stiffness=0.5`: in every training env the turn rate is not sampled directly. It is computed from the heading error (0.5 x error, clipped to the ang_vel_z range), so big heading errors give saturated turns of 1 rad/s.
- `rel_standing_envs=0.02`: only 2 percent of envs get a zero command.
- `resampling_time_range=(10, 10)`: a new command every 10 s. A 2.5 rad pivot at 0.8 rad/s takes about 3 s, so the training episodes did contain turns of that size, but as a mix with a random sampled forward and sideways speed, not at zero.
- The Go2 flat config (`go2/flat_env_cfg.py`) changes terrain, rewards and physics only; it leaves the command ranges alone. Observations are the 3-vector command plus joint and base state (no height scan on flat).

## What it means for the two cards
- 0.8 rad/s and 2.5 rad of heading change are inside the trained ranges, so a pure range violation does not explain the lock. A commanded (vx, vy) = (0, 0) with wz = 0.8 is a corner: both linear components are drawn uniformly from (-1, 1), so exact zero with a sustained turn is a thin slice, and the standing envs (2 percent) have wz = 0 too. This supports the arc card (12, keep vx at least 0.3 m/s): it moves the command off the thin slice into the dense part of the training distribution.
- The slow-turn card (13, wmax 0.5) keeps the thin slice. By this reading it should fix less than card 12. This is a reading of the config, not a measurement.
- A heading-style controller is closer to training than a rate controller: send a heading target and let a proportional rule (0.5 x error) produce wz, which is how every training env saw it. Not tried by fleet.

## Update: the shipped Go2 checkpoint's own env.yaml (closes the first "not verified" item below)
Source: `https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.0/Isaac/Samples/Policies/go2/physx_env.yaml` (27 KB, Last-Modified 2026-06-03), the env config the bundled Go2 policy is paired with. The path is named by `bundled/go2.py` in IsaacSim `main` (`physx_policy.pt` plus `physx_env.yaml`). Its `commands.base_velocity` block (lines 888 to 911) is identical to the Isaac Lab task: lin_vel_x and lin_vel_y in (-1, 1), ang_vel_z in (-1, 1), heading_command true, heading_control_stiffness 0.5, rel_heading_envs 1.0, rel_standing_envs 0.02, resampling 10 s. So the reading above holds for the shipped checkpoint, not only for the task config.
Still unverified: that the 6.0.1 install loads exactly this file (5.0 and 5.1 asset folders have no such file, 404; the 6.0 folder is what I opened), and whether the 6.0.1 example ran the physx or an older checkpoint.

## Not verified
- The Isaac Sim 6.0.1 stock Go2 policy (`isaacsim.robot.policy.examples`, used by fleet) may be a different checkpoint from this task's config (its own training run, own ranges). I did not open the Isaac Sim policy source or its model card, so the ranges above are the Isaac Lab task's, not necessarily the checkpoint's.
- Isaac Lab `main` now uses Newton physics in the flat config; an older tag may differ.
- No log of the failed fleet run was read (the fleet branch is not in this worktree).

Cheapest check for fleet: read the command limits in `isaacsim.robot.policy.examples` Go2 class and its `env.yaml` next to the checkpoint.
