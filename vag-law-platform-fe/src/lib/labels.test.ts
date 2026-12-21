import { describe, expect, it } from "vitest";
import { legalStatusLabel, localIsoDate } from "./labels";

describe("labels", () => {
  it("formats the local calendar day, not the UTC one", () => {
    expect(localIsoDate(new Date(2026, 0, 5, 1, 30))).toBe("2026-01-05");
  });
  it("falls back to the raw status code", () => {
    expect(legalStatusLabel("effective")).toBe("Còn hiệu lực");
    expect(legalStatusLabel("mystery")).toBe("mystery");
  });
});
