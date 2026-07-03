export interface User {
  id: number
  email: string
  full_name: string
  role: string
  tenant_id: number
  monthly_income: string
}

export interface Transaction {
  id: number
  txn_date: string
  description: string
  merchant: string
  category: string
  category_source: string
  amount: string
  txn_type: 'debit' | 'credit'
  account_name: string
  is_recurring: boolean
  recurring_group: string | null
}

export interface CashflowPoint {
  month: string
  inflow: string
  outflow: string
  net: string
}

export interface ForecastPoint {
  month: string
  projected_net: string
  lower: string
  upper: string
}

export interface BudgetStatus {
  id: number
  category: string
  monthly_limit: string
  spent: string
  remaining: string
  utilization_pct: number
  on_track: boolean
}

export interface RecurringGroup {
  merchant: string
  category: string
  avg_amount: string
  occurrences: number
  interval_days: number
  last_date: string
  is_subscription: boolean
}

export interface Client {
  id: number
  name: string
  email: string
  phone: string
  gstin: string
  address: string
}

export interface InvoiceItem {
  id: number
  description: string
  quantity: string
  unit_price: string
  tax_rate: string
  line_total: string
}

export interface Invoice {
  id: number
  invoice_number: string
  client_id: number
  status: string
  issue_date: string
  due_date: string
  subtotal: string
  tax_amount: string
  total: string
  amount_paid: string
  currency: string
  notes: string
  items: InvoiceItem[]
}

export interface ReceivablesSummary {
  total_outstanding: string
  total_overdue: string
  draft_count: number
  sent_count: number
  overdue_count: number
  paid_this_month: string
  aging: Record<string, string>
}

export interface Loan {
  id: number
  name: string
  loan_type: string
  lender: string
  principal: string
  annual_rate: string
  tenure_months: number
  start_date: string
  status: string
  emi: string
  outstanding_principal: string
  total_interest: string
  months_elapsed: number
  months_remaining: number
}

export interface AmortizationRow {
  month: number
  payment_date: string
  emi: string
  principal_component: string
  interest_component: string
  outstanding: string
}

export interface DebtOverview {
  total_outstanding: string
  total_emi_monthly: string
  foir: number
  loan_count: number
  weighted_avg_rate: number
  debt_health: string
}

export interface Holding {
  id: number
  portfolio_id: number
  symbol: string
  name: string
  asset_class: string
  sector: string
  quantity: string
  avg_buy_price: string
  current_price: string
}

export interface Portfolio {
  id: number
  name: string
  holdings: Holding[]
}

export interface AllocationSlice {
  label: string
  value: string
  pct: number
}

export interface InvestmentOverview {
  current_value: string
  invested_value: string
  unrealized_pnl: string
  allocation_by_class: AllocationSlice[]
  allocation_by_sector: AllocationSlice[]
  diversification_score: number
  concentration_flag: string | null
}

export interface RiskMetrics {
  invested_value: string
  current_value: string
  unrealized_pnl: string
  unrealized_pnl_pct: number
  annualized_volatility: number | null
  sharpe_ratio: number | null
  beta: number | null
  var_95_1d_pct: number | null
  var_95_1d_amount: string | null
  data_note: string
}

export interface RebalanceSuggestion {
  asset_class: string
  current_pct: number
  target_pct: number
  action: 'increase' | 'reduce' | 'hold'
  explanation: string
}

export interface HealthComponent {
  score: number
  weight: number
  detail: string
}

export interface HealthOut {
  score: number
  grade: string
  components: Record<string, HealthComponent>
  computed_at: string
}

export interface Insight {
  id: number
  insight_type: string
  severity: 'info' | 'warning' | 'critical'
  title: string
  explanation: string
  recommendation: string
  data: Record<string, unknown>
  status: string
  created_at: string
}

export interface Notification {
  id: number
  kind: string
  title: string
  body: string
  is_read: boolean
  created_at: string
}

export interface AuditEntry {
  id: number
  user_id: number | null
  action: string
  entity_type: string
  entity_id: number | null
  meta: Record<string, unknown>
  created_at: string
}

export interface UpcomingItem {
  kind: 'bill' | 'emi' | 'invoice_due'
  label: string
  amount: string
  due_date: string
}

export interface Dashboard {
  net_worth: string
  net_worth_breakdown: Record<string, string>
  health_score: number | null
  health_grade: string | null
  cashflow_last_6m: CashflowPoint[]
  month_inflow: string
  month_outflow: string
  upcoming: UpcomingItem[]
  receivables_outstanding: string
  receivables_overdue: string
  budget_alerts: number
  active_insights: number
  unread_notifications: number
  portfolio_value: string
  total_debt: string
  recent_activity: AuditEntry[]
}

export interface SearchResult {
  entity_type: string
  entity_id: number
  title: string
  subtitle: string
  url: string
}

export interface SavingsGoal {
  id: number
  name: string
  category: string
  target_amount: string
  saved_amount: string
  remaining: string
  target_date: string | null
  status: string
  progress_pct: number
  monthly_needed: string | null
  on_track: boolean
  pace_note: string
  created_at: string
}

export interface GoalContribution {
  id: number
  amount: string
  note: string
  contributed_on: string
}

export const GOAL_CATEGORIES = [
  'emergency', 'travel', 'gadget', 'education', 'home', 'vehicle', 'investment', 'other',
] as const

export const CATEGORIES = [
  'food_dining', 'groceries', 'transport', 'fuel', 'shopping', 'entertainment',
  'utilities', 'rent', 'emi_payment', 'insurance', 'medical', 'education',
  'travel', 'subscriptions', 'investments', 'transfers', 'salary',
  'business_income', 'fees_charges', 'cash_withdrawal', 'other',
] as const

export const prettyCategory = (c: string) =>
  c.replace(/_/g, ' ').replace(/\b\w/g, (m) => m.toUpperCase())
