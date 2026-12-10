Scout's `diagnose.py` (mini/div/scout, docs/research/scout/isaac_residual/) run on CPU in the rtos-recon container,
with `lpips_shim.py` standing in for the lpips package (torchmetrics LPIPS alex, the sealed scorer's backend).
Pairs: Isaac training render of view i against 3DGRUT's `c28/grut_train/render_i.png`, six views each.
Not part of card 29's locked metric; recorded for its result note.

`shift_map_c28.txt`: `sim/sunny-scene-recon/colab/shift_map.py` on the same six views, three pairs each (card 28's Isaac
render against 3DGRUT's, Isaac against the photo, 3DGRUT against the photo), fitting dx and dy over 256 px tiles as a
constant at the principal point plus slopes per 1000 px in u and v. This is the evidence card 31 is built on.
