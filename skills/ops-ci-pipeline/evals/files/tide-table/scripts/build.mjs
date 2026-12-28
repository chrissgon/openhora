import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { table } from "../src/table.js";
mkdirSync("site", { recursive: true });
writeFileSync("site/index.html", `<!doctype html><title>Tides</title>${table(JSON.parse(readFileSync("src/tides.json", "utf8")))}\n`);
console.log("site/index.html written");
