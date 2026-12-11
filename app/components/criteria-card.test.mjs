import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";

const require = createRequire(import.meta.url);
const source = readFileSync(new URL("./criteria-card.tsx", import.meta.url), "utf8");
const code = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX },
}).outputText;
const exports = {};
vm.runInNewContext(code, {
  exports,
  require: (name) => name === "@/lib/outputs"
    ? { text: (value) => Array.isArray(value) ? value.join("\n") : value }
    : require(name),
});

const criteria = { criteria: { "1": "Weak" }, prompt: "Prompt", scores: { apple: 1 } };

test("renders both scoring passes and their agreement", () => {
  const html = renderToStaticMarkup(React.createElement(exports.CriteriaCard, {
    criteria: { ...criteria, scores_2: { apple: 5 }, agreement: { mean_absolute_difference: 4 } },
    number: 1,
  }));
  assert.match(html, /Pass 1/);
  assert.match(html, /Pass 2/);
  assert.match(html, /Pass agreement \(mean absolute difference\)/);
  assert.match(html, /4\.00/);
  assert.match(html, />5<\/span>/);
});

test("renders legacy scores without a second pass or agreement", () => {
  const html = renderToStaticMarkup(React.createElement(exports.CriteriaCard, { criteria, number: 1 }));
  assert.match(html, />Score<\/th>/);
  assert.doesNotMatch(html, /Pass 2|Pass agreement/);
});
