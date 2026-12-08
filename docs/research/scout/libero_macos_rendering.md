# Does LIBERO render on the arm64 Mac mini? Source read, not run

Question left open in `smolvla_apple_silicon.md`: LeRobot says LIBERO is Linux only; can robosuite 1.4.0 (the LIBERO pin) render offscreen on macOS?

## What the sources say

- LeRobot `pyproject.toml` (raw, main): `hf-libero>=0.1.5,<0.2.0; sys_platform == 'linux'`, and `lerobot[libero]; sys_platform == 'linux'` in `all`. So the Linux-only label is a pip marker, not a statement that rendering fails. On macOS `pip install lerobot[libero]` exits 0 and installs no simulator (search-snippet claim, unverified).
- `hf-libero` 0.1.5 on PyPI (MIT, Requires-Dist read via the PyPI JSON): `robosuite==1.4.0`, `bddl==1.0.1`, `mujoco>=3.0.0,<3.9.0`, `gymnasium>=0.29.0`, no Linux-only dependency listed. Original LIBERO `requirements.txt` pins `robosuite==1.4.0`, `numpy==1.22.4`, `robomimic==0.2.0`, `gym==0.25.2` (old pins; numpy 1.22 has no py3.12 wheel, so use hf-libero).
- robosuite v1.4.0 source (tag tarball): `robosuite/macros.py` sets `MUJOCO_GPU_RENDERING = True`; `robosuite/utils/binding_utils.py` lines 37 to 43 then set `MUJOCO_GL=cgl` when `platform.system()` is Darwin, and "cgl" is in the valid list for Darwin (lines 51 to 52). Darwin falls to `GLFWGLContext` (lines 56 to 60), i.e. a glfw window context, not EGL or osmesa. setup.py needs `mujoco>=2.3.0`.
- MuJoCo ships `python/mujoco/cgl/` (file exists on main); I did not confirm the macOS arm64 wheel contains it.

## Reading

Nothing in robosuite 1.4.0 blocks macOS. The real risk is that the Darwin path creates a glfw context, which needs a window server session. Over `ssh macmini` with nobody logged in at the console that may fail with a glfw init error; run from a logged-in GUI session (Terminal, or `launchctl asuser`) if so. Not tested: I ran nothing and installed nothing.

Other known pitfalls for the smoke: use `hf-libero`, not original LIBERO (numpy pin); LIBERO policy inputs are flipped 180 degrees (see `pi05_libero_repro.md`); first run downloads assets; keep the run to one process (mini is shared with ECM).

## One-episode smoke for minilab (about 10 minutes)

1. `uv venv` py3.10 or 3.11, `pip install hf-libero`, plus `torch` for MPS.
2. `python -I -c "import robosuite; from libero.libero import benchmark"` then build `libero_spatial` task 0 env with `has_renderer=False, has_offscreen_renderer=True`, call `reset()` and `step` 20 times, time each step and save one `obs["agentview_image"]`.
3. If it errors with glfw, retry from a GUI session; if still failing, record the error text and send the 100 to 150 episode comparison to CHTC.
Pass criterion: a 256x256 non-black image and ms per env step, which replaces the assumed 10 to 50 ms in the rollouts-per-hour table.
