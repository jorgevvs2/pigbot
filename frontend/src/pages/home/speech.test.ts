import { expect, test } from "vitest";
import { afterTime, ASKING, SILENT, timeOf, type Speech } from "./speech";

test("the remarks take turns, with a silence between them", () => {
  let speech: Speech = SILENT;
  const story: [boolean, number, number][] = [];
  for (let i = 0; i < 6; i++) {
    story.push([speech.visible, speech.phrase, timeOf(speech)]);
    speech = afterTime(speech, 2);
  }
  expect(story).toEqual([
    [false, -1, 3200],
    [true, 0, 6000],
    [false, 0, 12_000],
    [true, 1, 6000],
    [false, 1, 12_000],
    [true, 0, 6000],
  ]);
});

test("the question goes away by itself, and then the next remark comes", () => {
  const asking: Speech = { ...SILENT, phrase: 0, ...ASKING };
  expect(timeOf(asking)).toBe(8000);
  const after = afterTime(asking, 3);
  expect(after).toEqual({ visible: false, asking: true, phrase: 0 });
  expect(timeOf(after)).toBe(12_000);
  expect(afterTime(after, 3)).toEqual({ visible: true, asking: false, phrase: 1 });
});

test("without remarks it says nothing", () => {
  expect(afterTime(SILENT, 0)).toBe(SILENT);
});
