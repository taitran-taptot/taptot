export const WIZARD_MIN_AGE = 0;
export const WIZARD_MAX_AGE = 65;

export function wizardAgeError(raw: string): string | null {
  const ageRaw = raw.trim();
  if (!ageRaw) return "Vui lòng nhập tuổi.";
  if (!/^\d+$/.test(ageRaw)) return "Tuổi chỉ gồm số nguyên, không thập phân hay ký tự lạ.";
  const age = Number(ageRaw);
  if (age < WIZARD_MIN_AGE || age > WIZARD_MAX_AGE) {
    return `Tuổi phải từ ${WIZARD_MIN_AGE} đến ${WIZARD_MAX_AGE}.`;
  }
  return null;
}
