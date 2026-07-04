// Visual identity per spend/income category — a colored glyph chip, the way
// consumer finance apps (CRED, Groww) make transaction lists scannable.

interface CatMeta {
  glyph: string
  color: string // hex, used for the chip background tint + icon
}

const META: Record<string, CatMeta> = {
  food_dining: { glyph: '🍽️', color: '#f97316' },
  groceries: { glyph: '🛒', color: '#16a34a' },
  transport: { glyph: '🚕', color: '#eab308' },
  fuel: { glyph: '⛽', color: '#ef4444' },
  shopping: { glyph: '🛍️', color: '#ec4899' },
  entertainment: { glyph: '🎬', color: '#8b5cf6' },
  utilities: { glyph: '💡', color: '#06b6d4' },
  rent: { glyph: '🏠', color: '#0ea5e9' },
  emi_payment: { glyph: '🏦', color: '#f43f5e' },
  insurance: { glyph: '🛡️', color: '#14b8a6' },
  medical: { glyph: '⚕️', color: '#ef4444' },
  education: { glyph: '🎓', color: '#6366f1' },
  travel: { glyph: '✈️', color: '#3b82f6' },
  subscriptions: { glyph: '🔁', color: '#a855f7' },
  investments: { glyph: '📈', color: '#22c55e' },
  transfers: { glyph: '↔️', color: '#64748b' },
  salary: { glyph: '💰', color: '#10b981' },
  business_income: { glyph: '💼', color: '#0d9488' },
  fees_charges: { glyph: '🧾', color: '#f59e0b' },
  cash_withdrawal: { glyph: '💵', color: '#84cc16' },
  other: { glyph: '•', color: '#94a3b8' },
}

export function categoryMeta(category: string): CatMeta {
  return META[category] ?? META.other
}
