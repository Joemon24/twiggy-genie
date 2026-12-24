// A conservative local gate for known credential formats, not a comprehensive secret audit.
import { execFileSync } from "node:child_process";

const rules = [
  /-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----/,
  /\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b/,
  /\b(?:AIza[A-Za-z0-9_-]{30,}|gsk_[A-Za-z0-9]{30,}|AKIA[A-Z0-9]{16})\b/,
  /postgres(?:ql)?:\/\/[^\s:@]+:[^\s@]+@/,
  /["']Authorization["']\s*:\s*["']Bearer [A-Za-z0-9_.-]{32,}/,
];
const git = (...args: string[]) => execFileSync("git", args, { encoding: "utf8" });
const files = git("diff", "--cached", "--name-only", "--diff-filter=ACM", "-z")
  .split("\0").filter(Boolean);
let failed = false;
for (const path of files) {
  if (/(^|\/)\.env(?:\.|$)/.test(path) && !path.endsWith(".env.example")) {
    console.error(`FAIL: environment file staged: ${path}`);
    failed = true;
  }
  const contents = git("show", `:${path}`);
  if (rules.some(rule => rule.test(contents))) {
    console.error(`FAIL: possible credential in ${path}; value withheld`);
    failed = true;
  }
}
if (failed) process.exit(1);
console.log(`PASS: known-secret patterns absent in ${files.length} staged files.`);
