import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";

const root = process.cwd();
const ignoredDirs = new Set([
  ".git",
  ".next",
  ".venv",
  "build",
  "coverage",
  "dist",
  "node_modules",
  "__pycache__",
  ".pytest_cache"
]);
const ignoredFiles = new Set([
  "package-lock.json",
  "scripts/secret-scan.mjs"
]);
const textExtensions = new Set([
  ".cjs",
  ".css",
  ".env",
  ".example",
  ".js",
  ".json",
  ".md",
  ".mjs",
  ".py",
  ".sql",
  ".ts",
  ".tsx",
  ".txt",
  ".yml",
  ".yaml"
]);

const patterns = [
  { name: "openai-style-secret", regex: /sk_[A-Za-z0-9]{20,}/ },
  { name: "github-token", regex: /gh[opsu]_[A-Za-z0-9_]{20,}/ },
  { name: "slack-token", regex: /xox[baprs]-[A-Za-z0-9-]{20,}/ },
  { name: "private-key", regex: /BEGIN [A-Z ]*PRIVATE KEY/ },
  { name: "raw-elevenlabs-key-assignment", regex: /ELEVENLABS_API_KEY[ \t]*=[ \t]*["']?[A-Za-z0-9_-]{20,}/ },
  { name: "raw-webhook-secret-assignment", regex: /WEBHOOK_SECRET[ \t]*=[ \t]*["']?[A-Za-z0-9_-]{20,}/ },
  { name: "sip-password-assignment", regex: /SIP_PASSWORD[ \t]*=[ \t]*["']?[^"'\s]{8,}/ }
];

function shouldRead(filePath) {
  const normalized = relative(root, filePath).replaceAll("\\", "/");
  if (ignoredFiles.has(normalized)) return false;
  const dot = normalized.lastIndexOf(".");
  if (dot === -1) return true;
  return textExtensions.has(normalized.slice(dot));
}

function walk(dir, files = []) {
  for (const entry of readdirSync(dir)) {
    if (ignoredDirs.has(entry)) continue;
    const path = join(dir, entry);
    const info = statSync(path);
    if (info.isDirectory()) {
      walk(path, files);
    } else if (info.isFile() && shouldRead(path)) {
      files.push(path);
    }
  }
  return files;
}

const findings = [];
for (const file of walk(root)) {
  const text = readFileSync(file, "utf8");
  for (const pattern of patterns) {
    if (pattern.regex.test(text)) {
      findings.push(`${relative(root, file)}: ${pattern.name}`);
    }
  }
}

if (findings.length > 0) {
  console.error("Secret scan failed:");
  for (const finding of findings) console.error(`- ${finding}`);
  process.exit(1);
}

console.log("Secret scan passed.");
