import fs from "node:fs/promises";
import path from "node:path";
import sharp from "sharp";

const root = path.resolve(process.argv[2] ?? ".");
const app = path.join(root, "third_party", "lantern");
const assets = path.join(app, "assets", "images");
const source = path.join(assets, "nvpn_mark.svg");

const original = await fs.readFile(source, "utf8");
const variants = {
  app: original,
  connected: original,
  disconnected: original
    .replaceAll("#0F766E", "#475569")
    .replaceAll("#34D399", "#94A3B8")
    .replaceAll("#6EE7B7", "#CBD5E1")
    .replaceAll("#A7F3D0", "#E2E8F0"),
  alert: original
    .replaceAll("#0F766E", "#B45309")
    .replaceAll("#34D399", "#F59E0B")
    .replaceAll("#6EE7B7", "#FDE68A")
    .replaceAll("#A7F3D0", "#FEF3C7"),
};

const adaptiveForeground = original.replace(/<rect\b[^>]*\/>\s*/, "");
await sharp(Buffer.from(adaptiveForeground))
  .resize(512, 512, { fit: "contain" })
  .png()
  .toFile(path.join(assets, "nvpn_adaptive_foreground.png"));

const pngs = [
  ["nvpn_app_icon.png", "app"],
  ["nvpn_connected.png", "connected"],
  ["nvpn_disconnected.png", "disconnected"],
  ["tray_nvpn_connected.png", "connected"],
  ["tray_nvpn_disconnected.png", "disconnected"],
  ["nvpn_alert.png", "alert"],
  ["tray_nvpn_alert.png", "alert"],
];

for (const [filename, variant] of pngs) {
  await sharp(Buffer.from(variants[variant]))
    .resize(512, 512, { fit: "contain" })
    .png()
    .toFile(path.join(assets, filename));
}

const windowsIcon = path.join(app, "windows", "runner", "resources", "app_icon.png");
await sharp(Buffer.from(variants.app))
  .resize(256, 256, { fit: "contain" })
  .png()
  .toFile(windowsIcon);

console.log("Rendered original N-VPN app, tray and Windows PNG icons.");
