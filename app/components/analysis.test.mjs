import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import ts from "typescript";

const require = createRequire(import.meta.url);
const source = readFileSync(new URL("./analysis.tsx", import.meta.url), "utf8");
const code = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX },
}).outputText;
const exports = {};
vm.runInNewContext(code, { exports, require });

function distribution(score) {
  return {
    mean: score,
    population_standard_deviation: 0,
    total_variation_from_uniform: 0.8,
    counts_by_score: Object.fromEntries(
      [1, 2, 3, 4, 5].map((value) => [value, {
        count: value === score ? 2 : 0,
        percent: value === score ? 100 : 0,
      }]),
    ),
  };
}

const analysis = {
  noun_count: 2,
  mean_absolute_difference: 4,
  criteria_1: distribution(1),
  criteria_2: distribution(5),
};
const props = { analysis, unit: "pairs", id: "analysis", title: "Analysis" };

test("pools run counts and computes metrics for the combined scores", () => {
  const html = renderToStaticMarkup(React.createElement(exports.AnalysisReport, { ...props, pooled: true }));
  assert.match(html, /Combined criteria/);
  assert.doesNotMatch(html, />Criteria [12]</);
  assert.match(html, /<dt>Mean<\/dt><dd>3\.00<\/dd>/);
  assert.match(html, /<dt>Population standard deviation<\/dt><dd>2\.00<\/dd>/);
  assert.match(html, /<dt>Total variation from uniform<\/dt><dd>0\.60<\/dd>/);
  assert.equal((html.match(/2 <span>\/ 50\.0%<\/span>/g) ?? []).length, 2);
  assert.match(html, /First-pass scores from both criteria/);
});

test("keeps adjective-level criteria distributions separate", () => {
  const html = renderToStaticMarkup(React.createElement(exports.AnalysisReport, props));
  assert.match(html, />Criteria 1</);
  assert.match(html, />Criteria 2</);
  assert.doesNotMatch(html, /Combined criteria/);
  assert.equal((html.match(/<dt>Population standard deviation<\/dt><dd>0\.00<\/dd>/g) ?? []).length, 2);
});

test("shows run pass agreement, including zero and partial coverage", () => {
  const html = renderToStaticMarkup(React.createElement(exports.AnalysisReport, {
    ...props, pooled: true,
    agreement: { meanAbsoluteDifference: 0, scoreCount: 3, rubricCount: 1, totalRubrics: 2 },
  }));
  assert.match(html, /Average pass agreement \(mean absolute difference\)/);
  assert.match(html, /Based on 3 scores across 1 of 2 rubrics/);
  assert.match(html, /<strong>0\.00<\/strong>/);
});

test("omits pass agreement when no two-pass data is available", () => {
  const html = renderToStaticMarkup(React.createElement(exports.AnalysisReport, { ...props, pooled: true }));
  assert.doesNotMatch(html, /Average pass agreement/);
});
