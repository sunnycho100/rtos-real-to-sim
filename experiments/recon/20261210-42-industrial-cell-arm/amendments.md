# Card 42 amendments (code only; card.json, checks and thresholds unchanged)

Locked at 77a74232 (on main as e518d538). Each change below went to CHTC before the run it names.

1. Attempt 1 (cluster 9464511, exit 3 after 15 s, no frame, no score): building the stage stopped at the first conveyor part, because the names conv_rail-1 and conv_leg10.64 hold a minus sign and a dot, which USD prim names do not allow (Sdf gives an empty path). Fix: the conveyor rails and legs are numbered (conv_rail0, conv_leg00 and so on); the selftest now asserts every authored part name is a unique USD identifier. Nothing else changed. The smoke gate worked as locked: c42_isaac.json was missing, so c42.sh exited 3.
