// Entry point for the 21 November 2026 world-news image.
//
// The poster is pre-rendered as entry.png next to this file. All this program
// does is copy that file, unchanged, from the bot directory into the output
// directory, after checking it really is a complete PNG. Because it only
// copies bytes, two runs always produce identical output.
//
// Reads MAKEFUN_BOT_DIR (default /bot) and MAKEFUN_OUTPUT_DIR (default
// /output). Exits non-zero on any failure.
import { copyFileSync, existsSync, mkdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const PNG_MAGIC = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const PNG_END = Buffer.from([0x49, 0x45, 0x4e, 0x44, 0xae, 0x42, 0x60, 0x82]);

function die(message: string): never {
  console.error(`entry: ${message}`);
  process.exit(1);
}

const botDir = process.env.MAKEFUN_BOT_DIR ?? "/bot";
const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
const source = join(botDir, "entry.png");
const target = join(outDir, "entry.png");

if (!existsSync(source)) die(`entry.png not found in ${botDir}`);

const bytes = readFileSync(source);
if (bytes.length < PNG_MAGIC.length + PNG_END.length) die("entry.png is too short to be a PNG");
if (!bytes.subarray(0, PNG_MAGIC.length).equals(PNG_MAGIC)) die("entry.png lacks the PNG signature");
if (!bytes.subarray(bytes.length - PNG_END.length).equals(PNG_END)) die("entry.png lacks the PNG IEND trailer");

mkdirSync(outDir, { recursive: true });
copyFileSync(source, target);

const written = statSync(target).size;
if (written !== bytes.length) die(`copy mismatch: wrote ${written} of ${bytes.length} bytes`);
console.log(`wrote ${target} (${written} bytes)`);
