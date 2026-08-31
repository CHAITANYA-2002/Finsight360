import { describe, expect, it } from 'vitest'
import { categoryMeta } from './categoryMeta'

// The backend's categoriser can only ever emit these; the chip in a transaction
// row is looked up by the same string, so the two lists have to agree.
const BACKEND_CATEGORIES = [
  'food_dining', 'groceries', 'transport', 'fuel', 'shopping', 'entertainment',
  'utilities', 'rent', 'emi_payment', 'insurance', 'medical', 'education',
  'travel', 'subscriptions', 'investments', 'transfers', 'salary',
  'business_income', 'fees_charges', 'cash_withdrawal', 'other',
]

describe('categoryMeta', () => {
  it('has a glyph and a colour for every category the backend can emit', () => {
    const fallback = categoryMeta('other')
    const missing = BACKEND_CATEGORIES.filter(
      (c) => c !== 'other' && categoryMeta(c).glyph === fallback.glyph,
    )
    expect(missing).toEqual([])
  })

  it('falls back to the neutral chip for an unknown category', () => {
    expect(categoryMeta('not_a_real_category')).toEqual(categoryMeta('other'))
  })

  it('never returns undefined, so a chip always renders', () => {
    for (const category of [...BACKEND_CATEGORIES, '', 'UPPERCASE', 'weird value']) {
      const meta = categoryMeta(category)
      expect(meta.glyph).toBeTruthy()
      expect(meta.color).toBeTruthy()
    }
  })

  it('returns a hex colour that CSS can use directly', () => {
    for (const category of BACKEND_CATEGORIES) {
      expect(categoryMeta(category).color).toMatch(/^#[0-9a-f]{6}$/i)
    }
  })

  it('is case sensitive, matching the backend enum exactly', () => {
    // The API sends lower_snake_case; anything else is a bug worth surfacing as
    // the neutral chip rather than silently guessing.
    expect(categoryMeta('FOOD_DINING')).toEqual(categoryMeta('other'))
  })

  it('gives income and spend categories distinguishable colours', () => {
    expect(categoryMeta('salary').color).not.toBe(categoryMeta('rent').color)
  })

  it('is a pure lookup — repeated calls agree', () => {
    expect(categoryMeta('groceries')).toEqual(categoryMeta('groceries'))
  })
})
