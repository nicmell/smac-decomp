// Map tiles exist only where x + y is even. Tile (x, y) is a diamond of
// w × h pixels centered half a tile width apart along x and half a tile
// height apart along y, so adjacent rows are staggered by w / 2.

export function tileCenter(x, y, w, h) {
  return { px: ((x + 1) * w) / 2, py: ((y + 1) * h) / 2 };
}

export function tileAt(px, py, w, h, width, height) {
  const u = (2 * px) / w - 1;
  const v = (2 * py) / h - 1;
  const s = Math.round((u + v) / 2);
  const t = Math.round((u - v) / 2);
  const x = s + t;
  const y = s - t;
  if (x < 0 || y < 0 || x >= width || y >= height) return null;
  return { x, y };
}

export function parseMap(text) {
  const lines = text.trim().split(/\r?\n/);
  if (lines[0].trim() !== "x,y,is_known,veh_at") {
    throw new Error("intestazione attesa: x,y,is_known,veh_at");
  }
  const tiles = new Map();
  let width = 0;
  let height = 0;
  for (const line of lines.slice(1)) {
    const [x, y, known, veh] = line.split(",").map(Number);
    if (![x, y, known, veh].every(Number.isInteger)) {
      throw new Error(`riga non valida: ${line}`);
    }
    const isKnown = known !== 0;
    tiles.set(`${x},${y}`, { x, y, known: isKnown, unit: isKnown && veh >= 0 ? veh : null });
    width = Math.max(width, x + 1);
    height = Math.max(height, y + 1);
  }
  return { tiles, width, height };
}

export function parseUnitNames(text) {
  const lines = text.trim().split(/\r?\n/);
  if (lines[0].trim() !== "id,name") throw new Error("intestazione attesa: id,name");
  const names = new Map();
  for (const line of lines.slice(1)) {
    const comma = line.indexOf(",");
    const id = Number(line.slice(0, comma));
    if (comma < 0 || !Number.isInteger(id)) throw new Error(`riga non valida: ${line}`);
    names.set(id, line.slice(comma + 1).trim());
  }
  return names;
}
