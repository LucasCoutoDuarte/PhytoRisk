// Fails when the locale files differ in keys or in interpolation placeholders.
import { readFileSync } from "node:fs";

const load = (lang) =>
  JSON.parse(readFileSync(new URL(`../src/locales/${lang}.json`, import.meta.url), "utf8"));

const flatten = (node, prefix = "") =>
  Object.entries(node).flatMap(([key, value]) =>
    typeof value === "object" ? flatten(value, `${prefix}${key}.`) : [[prefix + key, value]],
  );

const placeholders = (text) => (text.match(/{{.*?}}/g) ?? []).sort().join();

const reference = new Map(flatten(load("en")));
const problems = [];
for (const lang of ["pt", "es"]) {
  const entries = new Map(flatten(load(lang)));
  for (const key of new Set([...reference.keys(), ...entries.keys()])) {
    const [expected, actual] = [reference.get(key), entries.get(key)];
    if (!expected || !actual) problems.push(`${lang}: "${key}" is missing or empty on one side`);
    else if (placeholders(expected) !== placeholders(actual))
      problems.push(`${lang}: "${key}" has different placeholders`);
  }
}
if (problems.length > 0) {
  console.error(problems.join("\n"));
  process.exit(1);
}
console.log(`i18n OK: ${reference.size} keys in pt, en and es`);
