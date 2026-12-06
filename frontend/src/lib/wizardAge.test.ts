import { describe, expect, it } from "vitest";
import { wizardAgeError } from "./wizardAge";

describe("wizardAgeError", () => {
  it("accepts 0 and 65 and rejects 66", () => {
    expect(wizardAgeError("0")).toBeNull();
    expect(wizardAgeError("65")).toBeNull();
    expect(wizardAgeError("66")).toBe("Tuổi phải từ 0 đến 65.");
  });
});
