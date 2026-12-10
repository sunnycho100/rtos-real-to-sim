# Note from card 33 (2026-12-10), not an edit of this card

Card 33's DSLR check reran delivery_area's 44 DSLR photos at 1920 px through card 32's no-prior global_mapper command (the command poses.sh used for this card's da_sfm arm). All 44 registered, but at a median camera-centre error of 1.99 m. With view_graph_calibrator first it is 2.39 cm, close to the 11-26 figure (44 of 44, 2.3 cm), and with ETH3D's calibration fixed 0.38 cm. So this card's da_sfm result, when read, has to be judged with the missing focal prior in mind. poses.sh now exits without CALIB, so a rerun of da_sfm needs ETH3D's DSLR calibration scaled to 1920 px (as card 33's K arm did).

Source: experiments/recon/20261209-33-walked-focal-prior/evidence/c33_summary.json, card04_dslr_check.
