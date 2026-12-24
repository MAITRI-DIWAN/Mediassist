/** Money is whole cents everywhere in the API. Format only at the edge, and parse typed amounts without floats. */
export const formatMoney = (cents: number) =>
  (cents / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** "1250", "1,250.5" -> 125050. Returns null for anything that is not a positive amount with at most two decimals. */
export function parseMoneyToCents(input: string): number | null {
  const m = /^(\d{1,9})(?:\.(\d{1,2}))?$/.exec(input.trim().replace(/,/g, ""));
  if (!m) return null;
  const cents = Number(m[1]) * 100 + Number((m[2] ?? "").padEnd(2, "0") || 0);
  return cents > 0 ? cents : null;
}
