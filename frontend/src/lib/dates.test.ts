import { describe, expect, it } from "vitest";
import { addDays, parseDateParam, parseDateTimeLocal, startOfWeek, toDateParam } from "./dates";

describe("dates", () => {
  it("finds the Monday of the week", () => {
    expect(toDateParam(startOfWeek(new Date(2026, 11, 3, 15)))).toBe("2026-11-30"); // Thu 3 Dec
    expect(toDateParam(startOfWeek(new Date(2026, 11, 6, 23)))).toBe("2026-11-30"); // Sun 6 Dec
    expect(toDateParam(startOfWeek(new Date(2026, 10, 30, 0)))).toBe("2026-11-30"); // Mon itself
  });

  it("adds days keeping the local time", () => {
    const d = addDays(new Date(2026, 9, 1, 10, 0), 7);
    expect([d.getDate(), d.getHours()]).toEqual([8, 10]);
  });

  it("parses form values and rejects bad ones", () => {
    expect(parseDateTimeLocal("2026-12-03T14:45")?.getHours()).toBe(14);
    expect(parseDateTimeLocal("tomorrow")).toBeNull();
    expect(parseDateParam("2026-02-31")).toBeNull();
    expect(toDateParam(parseDateParam("2026-12-01")!)).toBe("2026-12-01");
  });
});
