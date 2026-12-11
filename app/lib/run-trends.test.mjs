import assert from "node:assert/strict";
import test from "node:test";
import { trendValues } from "./run-trends.ts";

test("uses the pooled difference and averages the two criteria metrics", () => {
  assert.deepEqual(trendValues({
    mean_absolute_difference: 1.25,
    criteria_1: { population_standard_deviation: 0.4, total_variation_from_uniform: 0.2 },
    criteria_2: { population_standard_deviation: 1.2, total_variation_from_uniform: 0.6 },
  }), { difference: 1.25, deviation: 0.8, variation: 0.4 });
});

test("excludes missing or incomplete analyses", () => {
  assert.equal(trendValues(null), null);
  assert.equal(trendValues({ mean_absolute_difference: 1 }), null);
  assert.equal(trendValues({
    mean_absolute_difference: 1,
    criteria_1: { population_standard_deviation: 1, total_variation_from_uniform: 0.2 },
    criteria_2: { population_standard_deviation: NaN, total_variation_from_uniform: 0.3 },
  }), null);
});
