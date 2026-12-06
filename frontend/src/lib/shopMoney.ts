/** Amount the customer still owes, or the stored total once a bank transfer is paid. */

export function orderPayableVnd(order: {
  total_vnd: number;
  amount_due_vnd?: number | null;
  payment_method?: string | null;
  payment_status?: string | null;
  bank_transfer?: { amount_vnd: number } | null;
}): number {
  const unpaidBank =
    order.payment_method === "bank_transfer" && order.payment_status !== "paid";
  if (!unpaidBank) return order.total_vnd;
  if (order.amount_due_vnd != null) return order.amount_due_vnd;
  if (order.bank_transfer?.amount_vnd != null) return order.bank_transfer.amount_vnd;
  return order.total_vnd;
}
