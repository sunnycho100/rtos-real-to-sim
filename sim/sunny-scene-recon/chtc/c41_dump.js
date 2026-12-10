// Card 41 input: minilab's Smart Factory replay (replay3d.html, case WF_111_0) sampled at 60 Hz with heights,
// so isaac_c41.py drives the stations from the page's own logic. Layout frame: x right in the top-down video
// frame, z down in it, y up, metres. Usage: node c41_dump.js DIR_WITH_replay3d.html > c41_states.json
const fs = require("fs"), vm = require("vm");
const html = fs.readFileSync(process.argv[2] + "/replay3d.html", "utf8");
const box = { window: {}, Math, console };
vm.createContext(box);
vm.runInContext(html.match(/<script id="logic">([\s\S]*?)<\/script>/)[1], box);
const P = box.window.REPLAY, HZ = 60, r = v => Math.round(v * 1e6) / 1e6;
const rows = [];
for (let i = Math.round(P.T_MIN * HZ); i <= Math.round(P.T_MAX * HZ); i++) {
  const t = i / HZ, c = P.hbwCrane(t), g = P.vgrTip(t), b = P.bucket(t), w = P.workpiece(t), a = P.activity(t);
  rows.push({ t: r(t), crane: { x: r(c.x), h: r(c.h), forkZ: r(c.forkZ) }, tip: { x: r(g.x), z: r(g.z), h: r(g.h), th: r(g.th), r: r(g.r), valve: g.valve },
              bucket: { x: r(b.x), z: r(b.z), h: r(b.h) }, wp: { x: r(w.x), z: r(w.z), h: r(w.h), where: w.where }, act: a.act });
}
const st = Object.fromEntries(Object.entries(P.STATIONS).map(([k, s]) => [k, { x0: s.x0, x1: s.x1, z0: s.z0, z1: s.z1, h: s.h }]));
console.log(JSON.stringify({ case: P.DATA.case, t0: P.DATA.t0, floor: P.DATA.floor, hz: HZ,
  acts: P.DATA.acts.map(a => ({ name: a.name, resource: a.resource, start: a.start, complete: a.complete })), ev: P.EV,
  stations: st, fit: { px: P.FIT.px, pz: P.FIT.pz }, slot1: P.SLOT1, pick: P.PICK, drop: P.DROP, wp: P.WP, bucket: P.BUCKET,
  belt_h: P.BELT_H, rail_z: P.RAIL_Z, rack_z: P.RACK_Z, oven_tray_h: P.OVEN_TRAY_H, hbw_dir: P.HBW_DIR, belt_x: P.hbwX(P.X_BELT), rows }));
