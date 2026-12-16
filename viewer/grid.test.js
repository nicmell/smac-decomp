import assert from "node:assert/strict";
import test from "node:test";

import { parseMap, tileAt, tileCenter } from "./grid.js";

const W = 28;
const H = 14;

test("points inside a diamond select that tile in two adjacent staggered rows", () => {
  // (32,20) is the tile with unit 6 in save 2101; (31,21) and (33,21) touch it
  // in the next row, half a tile to each side.
  for (const [x, y] of [
    [32, 20],
    [31, 21],
    [33, 21],
  ]) {
    const c = tileCenter(x, y, W, H);
    for (const [du, dv] of [
      [0, 0],
      [0.9, 0],
      [-0.9, 0],
      [0, 0.9],
      [0, -0.9],
      [0.45, 0.45],
    ]) {
      const hit = tileAt(c.px + (du * W) / 2, c.py + (dv * H) / 2, W, H, 48, 48);
      assert.deepEqual(hit, { x, y }, `offset ${du},${dv} from ${x},${y}`);
    }
  }
});

test("an unknown tile keeps no unit id even when veh_at reports one", () => {
  const map = parseMap("x,y,is_known,veh_at\n3,5,0,0\n32,20,1,6\n31,19,1,-1\n");
  assert.equal(map.tiles.get("3,5").unit, null);
  assert.equal(map.tiles.get("32,20").unit, 6);
  assert.equal(map.tiles.get("31,19").unit, null);
});
