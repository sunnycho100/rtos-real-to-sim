# Manipulation pitfalls (found 2026-12-08)

Things that cost a run each, so the next arm or job does not repeat them. The card that found each one is in brackets.

## MuJoCo arms built with MjSpec

- **Joint ranges default to degrees.** `MjSpec` compiles angles in degrees unless `spec.compiler.degree` is False, so a range of `[-2π, 2π]` becomes ±6.28°. The arm then sits on its limits and looks like weak servos. Give ranges in the spec's unit (`scripted_ur20.py` checks `spec.compiler.degree`). [UR20 dev runs before card 08]
- **Frame bodies break the parent-child contact exclusion.** MuJoCo skips contacts only between a body and its parent. With a fixed frame body between links (the DH layout), each link is a grandchild of the last, so overlapping joint spheres collide. Give robot geoms `contype=2, conaffinity=1`: no robot-robot contacts, scene contacts kept. [same]
- **One small round suction cup lets the load pivot.** A 4 cm adhesion cup under a 2 kg box carries almost no torque, and the box swings up to 7 cm under it. A 16 by 10 cm pad (box geom) holds it within 5 mm. [same]
- **Menagerie's Panda grip is weak for anything heavy.** Its finger servo has kp 100 N/m on the tendon, about 2.5 N closed on a 5 cm cube; cubes of 0.3 kg and up slip. kp 4000 reaches the 100 N force cap. Minilab's solver sweep shows kp 4000 needs implicit integration at 5 ms or less. [cards 03 to 05]
- **Close each trial's renderer.** Under OSMesa a `mujoco.Renderer` left to the garbage collector frees its GL context in the middle of a later trial; frames come out as noise or a frozen mirror while the physics is fine. [cards 08 and 09]

## Isaac Sim on CHTC

- **The NVIDIA driver `.run` ships old glvnd front ends.** Extracted by `vulkan_user.sh`, its libGL and libGLdispatch shadow the image's, and the RTX renderer fails (`_glapi_tls_Current`). Delete them after extraction (`chtc/isaac_job.sh`). [card 06 dev]
- **Some nodes cannot start Vulkan at all.** `vkCreateInstance` fails on certain L40S nodes whatever the driver (570 and 590 alike) while the same drivers work elsewhere. Isaac jobs exclude the shared list `harness/chtc_bad_nodes.txt` (`chtc/submit_isaac.sh`), run a `vulkaninfo` pre-flight that exits 7 in seconds, and retry on machines not yet tried. [card 07 dev; a driver-version pin was tried first and was wrong]
- **RTX annotators lag and start empty.** They return empty arrays until the renderer has produced frames, and trail the scene by a few updates: warm up before the first seed and render several updates past any camera move. [card 06 dev]
- **The stock Franka controller grasps at one hand angle.** Turned cubes (over about 30°) are never grasped; turning the hand by the cube yaw fixes it. [cards 06 and 07]

## Evidence for the video judge

- **An end view must show the target.** A low, distant view showed the T1 disc as a sliver and the judge could not tell centre-on-disc from on-the-rim (card 07 blocked at 16 of 20). Look straight down, close, robot hidden.
- **The T1 judge question is stricter than the predicate.** "Inside the green disc" against a predicate that passes any cube whose centre is within the disc radius. Kept as is in task v1; a v2 may reword it.

## CHTC jobs

- A batch `apptainer build` fails; build in an interactive build job (`chtc/start_build.sh`).
- Request scratch for the image: the 9.2 GB `rtos_openpi_v1.sif` needs `request_disk` of 16 GB or more.
- In the openpi image, use the shipped Python 3.11 (`/opt/uv-python` is read-only, so `uv` cannot install another).
- robosuite reads `CUDA_VISIBLE_DEVICES` as an index; HTCondor sets a GPU UUID. Set it to 0 for the rendering client.
- A held job (status 5) stays in the queue: background waits must watch for it as well as for the job leaving.
- GPU jobs need `+is_resumable = true`: most free L40S slots are on owner-prioritized nodes that take other jobs only as backfill. Without it a job sat idle for 30 minutes with 0 matching slots. [card 13 dev]
- X-VLA on LIBERO (for the VLA ranking card; read from its repo's evaluation/libero/libero_client.py and deploy.py): actions are
  absolute EEF targets (client sets robot.controller.use_delta = False), 10 dims per step (xyz, 6D rotation, gripper; gripper
  > 0.5 maps to 1.0, else -1.0), 6D turned into axis-angle by Gram-Schmidt then robosuite mat2quat and quat2axisangle. Only the
  agentview image is flipped (both axes); 256 x 256, no resize. Proprio after the first query is the model's own last
  predicted pose (not the measured state), padded to 20 dims. The whole 30-action chunk runs before the next query. Settle with 10
  gripper -1 steps; horizon 800 for Spatial. Server: FastAPI POST /act (json_numpy), fp32, transformers<=4.51.3; full checkpoint
  2toINF/X-VLA-Libero reports 98.1 average. Run it with its own client settings, not openpi's delta OSC wrapper.
