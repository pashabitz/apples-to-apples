import "server-only";

import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import { summarizeAgreement } from "./agreement";

export type Analysis = {
  noun_count: number;
  mean_absolute_difference: number;
  criteria_1: Distribution;
  criteria_2: Distribution;
};

type Distribution = {
  mean: number;
  population_standard_deviation: number;
  total_variation_from_uniform: number;
  counts_by_score: Record<string, { count: number; percent: number }>;
};

export type Criteria = {
  criteria: Record<string, string[] | string>;
  prompt: string[] | string;
  scores: Record<string, number>;
  scores_2?: Record<string, number>;
  agreement?: { mean_absolute_difference: number };
};

const outputDirectory = path.resolve(process.cwd(), "..", "output");

async function directories(directory: string) {
  const entries = await readdir(directory, { withFileTypes: true });
  return entries.filter((entry) => entry.isDirectory()).map((entry) => entry.name);
}

export async function getRuns() {
  return (await directories(outputDirectory)).sort().reverse();
}

export async function getRunDescription(run: string): Promise<string | null> {
  try {
    return (await readFile(path.join(outputDirectory, run, "description.txt"), "utf8")).trim();
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return null;
    throw error;
  }
}

export async function getAdjectives(run: string) {
  if (!(await getRuns()).includes(run)) return null;
  return (await directories(path.join(outputDirectory, run))).sort((a, b) =>
    a.localeCompare(b),
  );
}

async function readJson<T>(file: string): Promise<T> {
  return JSON.parse(await readFile(file, "utf8")) as T;
}

export async function getRunAnalysis(run: string): Promise<Analysis | null> {
  try {
    return await readJson<Analysis>(path.join(outputDirectory, run, "analysis.json"));
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return null;
    throw error;
  }
}

export async function getRunAgreement(run: string, adjectives: string[]) {
  const criteria = await Promise.all(adjectives.flatMap((adjective) =>
    [1, 2].map((number) =>
      readJson<Criteria>(path.join(outputDirectory, run, adjective, `criteria_${number}.json`)),
    ),
  ));
  return summarizeAgreement(criteria);
}

export async function getAdjectiveData(run: string, adjective: string) {
  const adjectives = await getAdjectives(run);
  if (!adjectives?.includes(adjective)) return null;
  const directory = path.join(outputDirectory, run, adjective);
  const [analysis, first, second] = await Promise.all([
    readJson<Analysis>(path.join(directory, "analysis.json")),
    readJson<Criteria>(path.join(directory, "criteria_1.json")),
    readJson<Criteria>(path.join(directory, "criteria_2.json")),
  ]);
  return { analysis, first, second };
}

export function formatRun(run: string) {
  const match = /^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})$/.exec(run);
  if (!match) return run;
  const [, year, month, day, hour, minute, second] = match;
  const date = new Date(Date.UTC(Number(year), Number(month) - 1, Number(day)));
  const label = new Intl.DateTimeFormat("en-US", {
    month: "long",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(date);
  return `${label} · ${hour}:${minute}:${second}`;
}

export function text(value: string | string[]) {
  return Array.isArray(value) ? value.join("\n") : value;
}
