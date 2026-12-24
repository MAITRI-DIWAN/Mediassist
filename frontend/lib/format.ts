/** "2027-01-12 09:00" -> parts. Parsed manually so there is no timezone shift. */
function parts(start: string) {
  const [d, t] = start.split(" ");
  const [y, m, day] = d.split("-").map(Number);
  const [hh, mm] = t.split(":").map(Number);
  return { date: new Date(y, m - 1, day), hh, mm, key: d };
}

export function dayKey(start: string): string {
  return parts(start).key;
}

export function formatDay(start: string, long = false): string {
  return parts(start).date.toLocaleDateString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    ...(long ? { year: "numeric" } : {}),
  });
}

export function formatTime(start: string): string {
  const { hh, mm } = parts(start);
  const h12 = hh % 12 || 12;
  return `${h12}:${String(mm).padStart(2, "0")} ${hh < 12 ? "AM" : "PM"}`;
}

export function formatWhen(start: string): string {
  return `${formatDay(start, true)} · ${formatTime(start)}`;
}

export function groupByDay<T extends { start: string }>(slots: T[]): [string, T[]][] {
  const map = new Map<string, T[]>();
  for (const s of slots) {
    const k = dayKey(s.start);
    map.set(k, [...(map.get(k) ?? []), s]);
  }
  return [...map.entries()];
}
