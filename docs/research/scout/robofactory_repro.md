# RoboFactory two-agent reproduction plan (scout, 2026-12-08)

For fleet. "V" = read this run from the primary source; "U" = not opened or not determined. Nothing was run (the mini has no GPU and RoboFactory renders with Vulkan).

## What to reproduce

Diffusion Policy (DP) success on the 2-agent tasks, 150 demos, 300 epochs (arXiv 2503.16408 Table 2, V):

| Task | 50 | 100 | 150 |
|---|---|---|---|
| Lift Barrier | 24 | 60 | 58 |
| Pass Shoe | 9 | 20 | 12 |
| Place Food | 5 | 23 | 20 |
| Two Robots Stack Cube | 14 | 27 | 20 |
| 2-agent average | 13 | 32.5 | 27.5 |

Start with **LiftBarrier-rf** (`configs/table/lift_barrier.yaml`, two Franka Panda arms lift one steel barrier together): highest published number (58 at 150 demos), and the Table 3 architecture ablation reports the same cell as the "separate policies, local view" line (58), so the default recipe is the one that scores 58. Other architectures on the same task: shared/global 49, shared/local 4, separate/global 26 (V, Table 3). Then the other three 2-agent tasks.

Expected, with the noise to allow for: 100 scene configurations per task, so the standard error of one cell is about 5 points at 58% (sqrt(0.58 x 0.42 / 100) = 4.9). The paper's cells are single runs and not monotone in demos (Pass Shoe 20 then 12, Three Robots Stack Cube 8, 2, 22), so a reproduction within about 10 points of 58 on Lift Barrier is a match; do not read more into a 2-agent average within 7 points of 27.5.

## Exact pins

- Repo `MARS-EAI/RoboFactory`, MIT (LICENSE file read, GitHub API says `mit`; V). The repo has 35 commits, first on 2025-03-21, last push 2026-12-02. Pin the commit hash at run time (not recorded here, U).
- **ManiSkill: `mani_skill==3.0.0b12`** from `robofactory/requirements.txt` (V). The root `setup.py` lists unpinned `mani_skill`, and the README says `pip install -r requirements.txt` from the root, but the file is at `robofactory/requirements.txt`; the unpinned install would pull 3.0.1 (PyPI latest, V), which the repo was not written against. Other pins in that file: `torch==2.6.0`, `torchvision==0.21.0`, `zarr==2.18.2`, `hydra-core==1.3.2`, `dill==0.3.9`, `einops==0.8.1`, `diffusers==0.32.2`, `pandas==2.2.3`, `numba==0.60.0`. Python 3.9 (README conda line).
- ManiSkill 3 code is Apache-2.0 (from our earlier card, not re-read this run, U). SAPIEN needs Vulkan; the README lists `libgl1 libglvnd0 libegl1-mesa libgles2-mesa libopengl0` for headless Debian. Assets are downloaded by `python script/download_assets.py` and RoboCasa scenes by `python -m mani_skill.utils.download_asset RoboCasa`; asset licenses were not read (U), so keep the run internal.

## Steps and commands (all from the README, V)

1. `python script/download_assets.py`, then smoke `python script/run_task.py configs/table/lift_barrier.yaml`.
2. Data: `python script/generate_data.py --config configs/table/lift_barrier.yaml --num 150 --save-video`. Demos come from GPT-4o subgoals plus motion primitives checked by RoboChecker (paper section on data generation). The repo also has a built-in heuristic backend that needs no API key (`robofactory/brain`, README); whether `generate_data.py` needs a key is U. If the scripted path needs an OpenAI key, ask RTOS before running, since that is paid spend.
3. Convert: `parse_h5_to_pkl_multi.py --task_name LiftBarrier-rf --load_num 150 --agent_num 2`, then `parse_pkl_to_zarr_dp.py` once per agent id (0 and 1).
4. Train one DP per agent: `bash policy/Diffusion-Policy/train.sh LiftBarrier-rf 150 <agent_id> 100 0` (seed 100, GPU 0). 
5. Eval: `bash policy/Diffusion-Policy/eval_multi.sh configs/table/lift_barrier.yaml 150 300 0 LiftBarrier-rf` (DEBUG_MODE 0 so no window opens on a headless node; README example uses 1).

## Compute

Paper (V): DP trained 300 epochs on one RTX 4090, "around 5 hours" for 150 demos of average length 205; observations RGB 320x240 from a global and an ego view; horizon 8, 3 observation steps, 6 action steps; batch 128, AdamW 1e-4. With one policy per agent that is about 10 GPU hours for a 2-agent task, and 40 for the four 2-agent tasks, on a 24 GB card; any 48 GB L40S fits. Eval is 100 episodes per task (rendering, small). Data generation is CPU plus render, about 150 episodes, time U. Total for the Lift Barrier first pass: about 10 to 12 GPU hours on CHTC, sequential-safe.

## Known pitfalls

- Evaluation seeds are not published ("100 distinct scene configurations", V), and the step limit is twice the mean of a 20-sample warm-up (V), so our number depends on that warm-up; log it.
- README path mismatch for requirements (above) and `DEBUG_MODE=1` in the example opens a window.
- DP is the only policy the paper reports; there is no VLA row and no scripted-controller row in Table 2. But Table 4 (V) gives the data-generation success of the scripted planner with all constraints: Lift Barrier 97.5, Three Robots Stack Cube 98.9, Take Photo 88.2 (logical-only: 80.2, 62.5, 37.1). That is the closest published number for a scripted team controller, and it corrects my earlier report line that no scripted baseline exists: the draft card `cards/robofactory-team-size.json` beats DP at about 60 with a prediction low of 0.35, but the scripted line is near 97 on its three tasks, so the fair bar is the planner's own success, and the question for fleet is whether a scripted controller holds that when the arms stand on a mobile base or a twin scene.
- Isaac Sim is not involved: RoboFactory runs in ManiSkill/SAPIEN, so it cannot share a stage with our twins; it is a team-size benchmark for policies, not a deployment test.

## CooHOI pair carry (fleet F4) against RoboFactory: what each tests

RoboFactory 2-agent Lift Barrier tests whether two learned arm policies, each trained on its own demos with its own camera views, can lift one rigid barrier at the same moment from pixels: the difficulty is synchronised contact and timing, success is binary (barrier above a height, 58% for DP at 150 demos), the scene is a fixed table, and the arms are fixed-base so no locomotion or balance is involved. CooHOI pair carry (F4; 89.54% success, 3.86 cm precision on 15 to 40 kg boxes over 2 to 20 m, arXiv 2406.14558 Table 1, from `coordinated_carry_numbers.md`) tests whole-body coordination: two humanoids must walk, stay balanced and keep a box level while moving it to a target, using a shared policy with no pixels (state observations of itself and the box) and coordination only through the box's motion. So RoboFactory measures perception-to-contact synchronisation with imitation learning and a team-size axis, and CooHOI measures long-horizon locomotion and carrying under shared load with reinforcement learning, and the two numbers (58 against 89.5) must not be compared: different embodiment, observation, trainer and success definition. They meet only in being two-agent rigid-object lifts, so use RoboFactory for the agent-count scaling story and CooHOI for the humanoid carry in a twin.
