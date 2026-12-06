export const DURATION_OPTS = [30, 45, 60] as const;

export type SessionMinuteOption = (typeof DURATION_OPTS)[number];

/** Exact 30 stays 30. Every other value still snaps to 45 or 60. */
export function snapSessionMinutes(minutes: number): SessionMinuteOption {
  const n = Number.isFinite(minutes) ? minutes : 60;
  if (n === 30) return 30;
  const clamped = Math.max(45, Math.min(60, n));
  return ([45, 60] as const).reduce((best, bucket) =>
    Math.abs(bucket - clamped) < Math.abs(best - clamped) ? bucket : best,
  );
}
