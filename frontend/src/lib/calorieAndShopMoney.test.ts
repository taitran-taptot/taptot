import { describe, expect, it } from "vitest";
import { clampCalorieTarget } from "./nutrition";
import { orderPayableVnd } from "./shopMoney";

describe("clampCalorieTarget", () => {
  it("lifts a maintenance target under the female floor", () => {
    expect(clampCalorieTarget(900, "maintain", 0, 40, "female", 795)).toBe(1200);
  });

  it("keeps a target that is already above the floor", () => {
    expect(clampCalorieTarget(2200, "maintain", 0, 70, "male", 1600)).toBe(2200);
  });
});

describe("orderPayableVnd", () => {
  it("shows the amount due while a bank transfer is unpaid", () => {
    expect(
      orderPayableVnd({
        total_vnd: 0,
        amount_due_vnd: 250000,
        payment_method: "bank_transfer",
        payment_status: "awaiting_transfer",
      }),
    ).toBe(250000);
  });

  it("shows the stored total after the transfer is paid", () => {
    expect(
      orderPayableVnd({
        total_vnd: 250000,
        amount_due_vnd: 250000,
        payment_method: "bank_transfer",
        payment_status: "paid",
      }),
    ).toBe(250000);
  });
});
