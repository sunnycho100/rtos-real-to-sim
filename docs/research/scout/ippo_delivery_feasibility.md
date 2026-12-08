# IPPO on a heterogeneous delivery job: what the Isaac Lab API allows

Question (fleet card 20 decision: "next is a scripted vs IPPO-trained comparison on the delivery job"): can the IPPO scaffold that learned the Shadow Hand handover be pointed at an H1 plus Go2 delivery job?

## Verified from source
Source: `source/isaaclab/isaaclab/envs/direct_marl_env.py` on IsaacLab `main`, raw file read 2026-12-08.
- `DirectMARLEnv` keeps `observation_spaces` and `action_spaces` as per-agent dicts (accessors at lines 320 and 328, `_configure_env_spaces` at line 636), so two agents may have different observation and action sizes. An H1 and a Go2 fit the API.
- Rewards, observations and dones are dicts keyed by agent (`_get_observations` 748, `_get_rewards` 769, `_get_dones` 779), so each robot can have its own reward.
- A shared state for a centralised critic comes from `state_space` (-1 concatenates all observations, line 499). Rnd's card 07 found MAPPO (which uses it) did worse than IPPO on the handover, so IPPO is the right default.

## Not verified
- The handover env files (`direct/shadow_hand_over/`) returned 404 at the paths I guessed, so I did not read its config or skrl yaml. Fleet's copy in `sim/fleet/ippo/` is the reference for settings.
- Whether skrl's multi-agent IPPO accepts agents with different space sizes. I did not open skrl.

## Cost and risk (my judgement, not measured)
- The handover learned in about 2000 timesteps on a pass between two identical fixed hands. A delivery job needs walking policies for both robots. The shipped H1 and Go2 locomotion checkpoints take velocity commands (`h1_policy_command_range.md`, `go2_policy_command_range.md`), so the learned layer should output commands for those frozen policies, not joint torques.
- At 1 to 3 robots the best allocation plan gains at most 12 percent over nearest-first (`scripts/alloc_gap_output.txt`), so a learned allocator has little room to win. A learned allocator or avoidance policy is worth a card mainly to show the pipeline, not to beat scripted.

## For fleet
Prediction if run: the learned policy matches scripted throughput within 10 percent at best and loses more likely; success needs reward shaping on the dock queue (the contention model in `dock_contention_model.md` says the queue is the bottleneck).
