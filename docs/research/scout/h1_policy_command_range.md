# H1 shipped policy: command ranges vs fleet's H1 controller

Question: fleet's F3 job drives an H1 next to the Go2 (card 08). The Go2 locked after an in-place pivot. Does the H1 policy have the same thin-slice risk?

## What the shipped H1 policy was trained on
Source: `https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.0/Isaac/Samples/Policies/h1/physx_env.yaml` (20,743 bytes, Last-Modified 2026-06-03), fetched raw 2026-12-08 (same folder pattern as the Go2 file in `go2_policy_command_range.md`). `h1/env.yaml` is 404.

`commands.base_velocity` (lines 731 to 752):
- `lin_vel_x` 0.0 to 1.0 m/s. Never negative: the H1 policy never saw a backward command.
- `lin_vel_y` 0.0 to 0.0 (YAML alias `*id006`, defined at line 479 as the (0, 0) velocity range). Sideways walking was never trained.
- `ang_vel_z` -1.0 to 1.0 rad/s, `heading` -pi to pi, `heading_command: true`, `heading_control_stiffness 0.5`, `rel_heading_envs 1.0`, `rel_standing_envs 0.02`, `resampling_time_range` (10, 10) s.
- `decimation 4`, `dt 0.005` (50 Hz policy), `episode_length_s 20`.

## Against fleet's code (`sim/fleet/run_fleet.py` at this branch)
- Fleet already treats the H1 as non-holonomic (`holonomic=r["kind"] != "h1"`, line 197), so vy is 0. Matches training.
- `VMAX["h1"] = 0.6` and `WMAX = 0.8` are inside 0 to 1 and +-1.
- Corner: for the H1 the arc speed is forced to 0 (`vturn=0.0 if ... r["kind"] == "h1"`, line 198), so every H1 turn is a pure in-place turn, vx = 0 with wz up to 0.8. In training vx is drawn uniformly from 0 to 1, so vx near 0 with a sustained wz is the same thin slice that the Go2 lock sits in; heading-controlled envs saturate wz at 1 only when the heading error is above 2 rad, and then vx is a random draw, usually well above 0. This is a reading of the config, not a measurement. The H1 did not lock in card 08 (it was the waiting robot), so there is no failure to explain yet.
- Any reverse or "back up to give way" command would be out of range (vx below 0). Fleet's avoidance should not emit negative vx for the H1; I did not read the planner for that.

## For fleet
If an H1 stalls or falls in an in-place turn, give it a small vx (0.2 to 0.3 m/s) during the turn first, the same fix as the Go2 arc card. Clip vx to 0 or above for the H1.

## Not verified
- That the 6.0.1 install loads this `physx_env.yaml` for the H1 example (the Go2 caveat applies).
- No fleet log read; the H1's behaviour in turns is untested by me.
