import { readFileSync } from "node:fs";
import { receipt } from "../src/receipt.js";

const orders = JSON.parse(readFileSync(new URL("../data/orders.json", import.meta.url), "utf8"));
const order = orders.find((entry) => entry.id === Number(process.argv[2]));
if (!order) {
  console.error(`no order ${process.argv[2]}`);
  process.exit(1);
}
console.log(receipt(order));
