/** DIGIPIN: India Post's 10-character digital address for any ~4 m square in India, worked out on the phone.
 *  Same algorithm as India Post's open-source encoder (github.com/INDIAPOST-gov/digipin, Apache-2.0) and the
 *  server's copy (backend/app/integrations/digipin.py); both are tested against India Post's published examples. */
const GRID = [
  ["F", "C", "9", "8"],
  ["J", "3", "2", "7"],
  ["K", "4", "5", "6"],
  ["L", "M", "P", "T"],
];
const B = { minLat: 2.5, maxLat: 38.5, minLon: 63.5, maxLon: 99.5 };

export function digipin(lat: number, lon: number): string {
  if (!(lat >= B.minLat && lat <= B.maxLat && lon >= B.minLon && lon <= B.maxLon)) return "";
  let { minLat, maxLat, minLon, maxLon } = B;
  let out = "";
  for (let level = 0; level < 10; level++) {
    const latDiv = (maxLat - minLat) / 4;
    const lonDiv = (maxLon - minLon) / 4;
    let row = 3 - Math.floor((lat - minLat) / latDiv);
    let col = Math.floor((lon - minLon) / lonDiv);
    row = Math.max(0, Math.min(row, 3));
    col = Math.max(0, Math.min(col, 3));
    out += GRID[row][col];
    maxLat = minLat + latDiv * (4 - row);
    minLat = minLat + latDiv * (3 - row);
    minLon = minLon + lonDiv * col;
    maxLon = minLon + lonDiv;
  }
  return out;
}

/** Easier to read aloud or copy by hand: 39J 49L L8T4 (the code itself has no separators). */
export function spaced(code: string): string {
  return code.length === 10 ? `${code.slice(0, 3)} ${code.slice(3, 6)} ${code.slice(6)}` : code;
}
