import { afterEach, describe, expect, it, vi } from "vitest";
import {
  DEV_TEST_GIFT_CODE,
  formatGiftCodeField,
  formatGiftCodeInput,
  giftCodeFromPathname,
  giftCodeReady,
  isDevTestGiftCode,
} from "./giftCode";

describe("giftCode", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("keeps the reusable test code as 1", () => {
    expect(formatGiftCodeInput("1")).toBe(DEV_TEST_GIFT_CODE);
    expect(formatGiftCodeInput(" 1 ")).toBe("1");
    expect(isDevTestGiftCode("1")).toBe(true);
    expect(giftCodeReady("1")).toBe(true);
  });

  it("keeps TT fixed in the sticker field", () => {
    expect(formatGiftCodeField("")).toBe("TT");
    expect(formatGiftCodeField("T")).toBe("TT");
    expect(formatGiftCodeField("TT")).toBe("TT");
    expect(formatGiftCodeField("TTA")).toBe("TT-A");
    expect(formatGiftCodeField("1")).toBe("1");
  });

  it("formats sticker codes as TT-XXXX-XXXX", () => {
    expect(formatGiftCodeInput("tt7k3mp2qx")).toBe("TT-7K3M-P2QX");
    expect(giftCodeReady("TT-7K3M-P2QX")).toBe(true);
  });

  it("does not treat 1 as a ready code in production", () => {
    vi.stubEnv("NODE_ENV", "production");
    expect(isDevTestGiftCode("1")).toBe(false);
    expect(giftCodeReady("1")).toBe(false);
    expect(formatGiftCodeInput("1")).toBe("TT-1");
    expect(formatGiftCodeField("1")).toBe("TT-1");
  });

  it("reads /batdau/[ma] from the path", () => {
    expect(giftCodeFromPathname("/batdau/1")).toBe("1");
    expect(giftCodeFromPathname("/batdau/TT-7K3M-P2QX")).toBe("TT-7K3M-P2QX");
    expect(giftCodeFromPathname("/batdau")).toBe("");
  });
});
