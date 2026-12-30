// แมวเดิน 8 ทิศจากเอนจินของเราเอง (ไม่ใช้ AI สร้างรูป)
// ใช้: node tools/cat8.mjs <สีแมว> <โฟลเดอร์ปลายทาง>  → sheet.png (8 แถว=ทิศ, 8 คอลัมน์=เฟรม, ช่อง 64x64)
import fs from "fs"; import zlib from "zlib"; import path from "path";
const src = fs.readFileSync(new URL("../PortfolioWidget.js", import.meta.url), "utf8");
const SPR = JSON.parse(src.match(/^const SPR = (\{.*\});$/m)[1]);
const a = src.indexOf("function makeCatEngine"), b = src.indexOf("// @shared-end", a);
let code = src.slice(a, b);
// เอนจินเดิมหันได้ 4 ทิศ: เปิดให้รับมุมครึ่งทาง (0.5 = 45°) เฉพาะในสคริปต์นี้
const patch = (from, to) => { if (!code.includes(from)) throw new Error("engine changed: " + from); code = code.replace(from, to); };
patch("const [fx, fy] = DIRS[((dir % 4) + 4) % 4], gx = -fy, gy = fx;",
  "const [fx, fy] = Number.isInteger(dir) ? DIRS[((dir % 4) + 4) % 4] : [Math.cos(dir * Math.PI / 2), Math.sin(dir * Math.PI / 2)], gx = -fy, gy = fx;");
patch("yaw = camF > 0 ? Math.sign(camS) * 0.74 : 0", "yaw = camF > 0.01 ? (Math.abs(camS) > 0.01 ? Math.sign(camS) * 0.74 : 0) : camF > -0.01 ? Math.sign(camS) * 0.55 : 0");
const E = new Function("return " + code)()(SPR);
export const DIR8 = [["S", 0.5], ["SE", 0], ["E", 3.5], ["NE", 3], ["N", 2.5], ["NW", 2], ["W", 1.5], ["SW", 1]];

const crcT = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; crcT[n] = c >>> 0; }
const crc = (buf) => { let c = 0xffffffff; for (const x of buf) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
const chunk = (t, d) => { const l = Buffer.alloc(4); l.writeUInt32BE(d.length); const td = Buffer.concat([Buffer.from(t), d]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([l, td, c]); };
function png(w, h, rgba, file) {
  const raw = Buffer.alloc((w * 4 + 1) * h); for (let y = 0; y < h; y++) rgba.copy(raw, y * (w * 4 + 1) + 1, y * w * 4, (y + 1) * w * 4);
  const ih = Buffer.alloc(13); ih.writeUInt32BE(w, 0); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 6;
  fs.writeFileSync(file, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ih), chunk("IDAT", zlib.deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]));
}
const [color = "orange", out = "pixel_chars/orange/out"] = process.argv.slice(2);
const C = 64, N = 8, sheet = Buffer.alloc(C * N * C * N * 4);
let clipped = 0;
DIR8.forEach(([, dir], r) => {
  for (let i = 0; i < N; i++) {
    for (const [x, y, c] of E.catSprite("walk", i / N, color, dir, 1.0, {}).pix) {
      const X = x + 32, Y = y + 50;
      if (X < 0 || Y < 0 || X >= C || Y >= C) { clipped++; continue; }
      const j = ((r * C + Y) * C * N + i * C + X) * 4, n = parseInt(c.slice(1), 16);
      sheet[j] = n >> 16; sheet[j + 1] = (n >> 8) & 255; sheet[j + 2] = n & 255; sheet[j + 3] = 255;
    }
  }
});
fs.mkdirSync(out, { recursive: true });
png(C * N, C * N, sheet, path.join(out, "cat_walk_8dir.png"));
fs.writeFileSync(path.join(out, "cat_walk_8dir.json"), JSON.stringify({ cell: C, frames: N, frameMs: 115, anchor: [32, 50], rows: DIR8.map((d) => d[0]) }) + "\n");
console.log("sheet", C * N, "x", C * N, "clipped", clipped);
