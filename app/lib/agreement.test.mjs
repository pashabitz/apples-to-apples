import assert from "node:assert/strict";
import test from "node:test";
import { summarizeAgreement } from "./agreement.ts";

function rubric(scores, scores2, difference) {
  return {
    scores,
    scores_2: scores2,
    agreement: { mean_absolute_difference: difference },
  };
}

test("weights rubric agreement by the number of scored nouns and notes missing rubrics", () => {
  const result = summarizeAgreement([
    rubric({ a: 1, b: 2, c: 3 }, { a: 1, b: 2, c: 3 }, 0),
    rubric({ a: 1 }, { a: 5 }, 4),
    { scores: { a: 1 } },
  ]);
  assert.deepEqual(result, {
    meanAbsoluteDifference: 1,
    scoreCount: 4,
    rubricCount: 2,
    totalRubrics: 3,
  });
});

test("returns no agreement for legacy outputs", () => {
  assert.equal(summarizeAgreement([{ scores: { a: 1 } }, { scores: { b: 2 } }]), null);
});

test("rejects incomplete or invalid two-pass agreement data", () => {
  for (const criteria of [
    rubric({ a: 1 }, { b: 1 }, 0),
    rubric({}, {}, 0),
    rubric({ a: 1 }, { a: 1 }, 5),
  ]) {
    assert.throws(() => summarizeAgreement([criteria]), /Invalid two-pass rubric agreement data/);
  }
});
