export type MembershipRole = "owner" | "manager" | "cashier" | "accountant";

export interface User {
  id: string;
  name: string;
  email: string;
  phone: string | null;
  is_active: boolean;
  created_at: string;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface AuthResponse {
  user: User;
  tokens: TokenPair;
  is_demo?: boolean;
}

export interface Branch {
  id: string;
  business_id: string;
  name: string;
  address: string | null;
  is_default: boolean;
  is_active: boolean;
  created_at: string;
}

export interface BusinessSummary {
  id: string;
  name: string;
  business_type: string;
  gstin: string | null;
  upi_id?: string | null;
  address: string | null;
  currency: string;
  timezone: string;
  role: MembershipRole;
  is_active: boolean;
  created_at: string;
}

export interface BusinessDetail extends BusinessSummary {
  branches: Branch[];
}

export interface CreateBusinessPayload {
  name: string;
  business_type: string;
  gstin?: string;
  upi_id?: string;
  address?: string;
  default_branch_name: string;
  branch_address?: string;
}

export interface UpdateBusinessPayload {
  name?: string;
  business_type?: string;
  gstin?: string | null;
  upi_id?: string | null;
  address?: string | null;
}

export interface StaffMember {
  membership_id: string;
  user_id: string;
  name: string;
  email: string;
  phone: string | null;
  role: MembershipRole;
  is_active: boolean;
  created_at: string;
}

export interface InviteStaffPayload {
  name: string;
  email: string;
  password: string;
  phone?: string;
  role: "cashier" | "manager";
}

// --- Phase 2: Catalog & Inventory ---
export interface Category {
  id: string;
  business_id: string;
  name: string;
  description: string | null;
  created_at: string;
}

export interface Unit {
  id: string;
  business_id: string;
  name: string;
  symbol: string;
  created_at: string;
}

export interface Product {
  id: string;
  business_id: string;
  category_id: string | null;
  category_name: string | null;
  unit_id: string;
  unit_symbol: string;
  sku: string;
  barcode: string | null;
  hsn_sac: string | null;
  batch_number?: string | null;
  expiry_date?: string | null;
  days_to_expiry?: number | null;
  is_expired?: boolean;
  is_expiring_soon?: boolean;
  name: string;
  description: string | null;
  cost_price: string;
  selling_price: string;
  tax_rate: string;
  reorder_level: string;
  current_stock: string;
  is_low_stock: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface CreateProductPayload {
  category_id?: string | null;
  unit_id?: string | null;
  sku: string;
  barcode?: string | null;
  hsn_sac?: string | null;
  batch_number?: string | null;
  expiry_date?: string | null;
  name: string;
  description?: string;
  cost_price: string;
  selling_price: string;
  tax_rate: string;
  reorder_level: string;
  opening_stock: string;
  warehouse_id?: string | null;
}

export interface Warehouse {
  id: string;
  business_id: string;
  branch_id: string;
  name: string;
  is_default: boolean;
  is_active: boolean;
}

export interface StockBalance {
  id: string;
  business_id: string;
  product_id: string;
  product_name: string;
  sku: string;
  barcode: string | null;
  unit_symbol: string;
  warehouse_id: string;
  warehouse_name: string;
  quantity: string;
  reorder_level: string;
  is_low_stock: boolean;
  updated_at: string;
}

export interface StockMovementCreatePayload {
  product_id: string;
  warehouse_id?: string | null;
  movement_type: "opening_stock" | "purchase_in" | "adjustment";
  quantity_delta: string;
  notes: string;
}

export interface StockMovement {
  id: string;
  business_id: string;
  product_id: string;
  warehouse_id: string;
  movement_type: string;
  quantity_delta: string;
  reference_type: string | null;
  reference_id: string | null;
  notes: string | null;
  created_by: string;
  created_at: string;
}

// --- Phase 2: Customers & Suppliers ---
export interface CustomerAddress {
  id: string;
  customer_id: string;
  label: string;
  line1: string;
  city: string | null;
  state: string | null;
  postal_code: string | null;
}

export interface Customer {
  id: string;
  business_id: string;
  name: string;
  phone: string | null;
  email: string | null;
  gstin: string | null;
  notes: string | null;
  outstanding_balance: string;
  created_at: string;
}

export interface CustomerKhataEntry {
  id: string;
  entry_type: "credit_sale" | "invoice" | "payment";
  reference_number: string;
  amount: string;
  payment_method: string;
  notes: string | null;
  occurred_at: string;
}

export interface CustomerKhataSummary {
  total_credit_given: string;
  total_paid: string;
  pos_credit_balance: string;
  invoice_due_balance: string;
  outstanding_balance: string;
}

export interface CustomerPayment {
  id: string;
  business_id: string;
  customer_id: string;
  amount: string;
  payment_method: InvoicePaymentMethod;
  payment_date: string;
  notes: string | null;
  journal_entry_id: string | null;
  created_at: string;
}

export interface CustomerDetail extends Customer {
  addresses: CustomerAddress[];
  purchase_summary: {
    total_orders: number;
    completed_orders: number;
    total_spent: string;
    last_purchase_at: string | null;
  };
  recent_sales: {
    id: string;
    sale_number: string;
    status: string;
    total_amount: string;
    payment_method: string;
    created_at: string;
  }[];
  khata_summary: CustomerKhataSummary;
  khata_entries: CustomerKhataEntry[];
  payments: CustomerPayment[];
}

export interface Supplier {
  id: string;
  business_id: string;
  name: string;
  contact_person: string | null;
  phone: string | null;
  email: string | null;
  gstin: string | null;
  address: string | null;
  created_at: string;
}

// --- Phase 2: Sales ---
export type PaymentMethod = "cash" | "upi" | "card" | "bank_transfer" | "credit";
export type SaleStatus = "completed" | "refunded";

export interface SaleItem {
  id: string;
  product_id: string;
  product_name: string;
  sku: string;
  unit_symbol: string;
  quantity: string;
  unit_price: string;
  discount_amount: string;
  tax_rate: string;
  line_total: string;
}

export interface Refund {
  id: string;
  business_id: string;
  sale_id: string;
  reason: string;
  refund_amount: string;
  created_by: string;
  created_at: string;
}

export interface Sale {
  id: string;
  business_id: string;
  branch_id: string;
  warehouse_id: string;
  customer_id: string | null;
  customer_name: string | null;
  sale_number: string;
  status: SaleStatus;
  subtotal: string;
  discount_amount: string;
  tax_amount: string;
  total_amount: string;
  payment_method: PaymentMethod;
  notes: string | null;
  created_by: string;
  created_at: string;
  items: SaleItem[];
  refunds: Refund[];
}

export interface CreateSalePayload {
  customer_id?: string | null;
  branch_id?: string | null;
  warehouse_id?: string | null;
  discount_amount: string;
  payment_method: PaymentMethod;
  notes?: string;
  items: {
    product_id: string;
    quantity: string;
    unit_price?: string;
    discount_amount: string;
  }[];
}

// --- Phase 3: Billing & Finance ---
export type PricingMode = "tax_exclusive" | "tax_inclusive";
export type InvoiceStatus =
  | "draft"
  | "issued"
  | "partially_paid"
  | "paid"
  | "cancelled";
export type InvoicePaymentMethod =
  | "cash"
  | "upi"
  | "bank_transfer"
  | "card"
  | "cheque";
export type AccountType =
  | "asset"
  | "liability"
  | "equity"
  | "revenue"
  | "expense";

export interface InvoiceItem {
  id: string;
  product_id: string | null;
  description: string;
  hsn_sac: string | null;
  quantity: string;
  unit_price: string;
  discount_amount: string;
  taxable_amount: string;
  tax_rate: string;
  cgst_amount: string;
  sgst_amount: string;
  igst_amount: string;
  line_total: string;
}

export interface InvoicePayment {
  id: string;
  business_id: string;
  invoice_id: string;
  customer_id: string | null;
  payment_date: string;
  amount: string;
  method: InvoicePaymentMethod;
  reference_number: string | null;
  notes: string | null;
  created_by: string;
  created_at: string;
}

export type ReturnReasonCategory = "customer_returned" | "damaged" | "expired";
export type WriteOffReason = "damaged" | "expired" | "shrinkage";

export interface StockWriteOffResponse {
  movement: StockMovement;
  expense_id: string | null;
  loss_amount: string;
  new_quantity: string;
}

export interface CreditNote {
  id: string;
  business_id: string;
  invoice_id: string | null;
  sale_id?: string | null;
  credit_note_number: string;
  reason: string;
  return_reason_type?: string | null;
  restocked?: boolean;
  subtotal: string;
  cgst_total: string;
  sgst_total: string;
  igst_total: string;
  total_amount: string;
  created_by: string;
  created_at: string;
}

export interface SaleReturnResponse {
  sale: Sale;
  credit_note: CreditNote;
  restocked: boolean;
}

export interface Invoice {
  id: string;
  business_id: string;
  branch_id: string;
  sale_id: string | null;
  customer_id: string | null;
  customer_name: string | null;
  customer_gstin: string | null;
  invoice_number: string | null;
  invoice_date: string;
  due_date: string | null;
  place_of_supply_state: string;
  pricing_mode: PricingMode;
  status: InvoiceStatus;
  subtotal: string;
  discount_total: string;
  cgst_total: string;
  sgst_total: string;
  igst_total: string;
  grand_total: string;
  amount_paid: string;
  balance_due: string;
  notes: string | null;
  finalized_at: string | null;
  created_by: string;
  created_at: string;
  items: InvoiceItem[];
  payments: InvoicePayment[];
  credit_notes: CreditNote[];
}

export interface CreateInvoicePayload {
  sale_id?: string | null;
  customer_id?: string | null;
  invoice_date?: string;
  due_date?: string;
  place_of_supply_state?: string;
  pricing_mode: PricingMode;
  notes?: string;
  items: {
    product_id?: string | null;
    description: string;
    hsn_sac?: string;
    quantity: string;
    unit_price: string;
    discount_amount: string;
    tax_rate: string;
  }[];
}

export interface Account {
  id: string;
  business_id: string;
  code: string;
  name: string;
  account_type: AccountType;
  is_system: boolean;
  is_active: boolean;
  created_at: string;
}

export interface JournalLine {
  id: string;
  account_id: string;
  account_code: string;
  account_name: string;
  debit_amount: string;
  credit_amount: string;
  description: string | null;
}

export interface JournalEntry {
  id: string;
  business_id: string;
  entry_number: string;
  entry_date: string;
  status: "draft" | "posted";
  reference_type: string | null;
  reference_id: string | null;
  memo: string;
  created_by: string;
  posted_at: string | null;
  created_at: string;
  total_debit: string;
  total_credit: string;
  lines: JournalLine[];
}

export interface Expense {
  id: string;
  business_id: string;
  branch_id: string;
  expense_account_id: string;
  expense_account_name: string;
  paid_from_account_id: string;
  paid_from_account_name: string;
  vendor_name: string;
  expense_date: string;
  amount: string;
  tax_amount: string;
  payment_method: InvoicePaymentMethod;
  reference_number: string | null;
  notes: string | null;
  journal_entry_id: string | null;
  created_by: string;
  created_at: string;
}

export interface FinancialReportSummary {
  profit_and_loss: {
    revenue: string;
    cogs: string;
    operating_expenses: string;
    total_expenses: string;
    net_profit: string;
  };
  receivables: {
    total_outstanding: string;
    overdue_amount: string;
    open_invoices_count: number;
    items: {
      invoice_id: string;
      invoice_number: string;
      customer_name: string | null;
      invoice_date: string;
      due_date: string | null;
      grand_total: string;
      amount_paid: string;
      balance_due: string;
      is_overdue: boolean;
    }[];
    khata_customers?: {
      customer_id: string;
      customer_name: string;
      customer_phone: string | null;
      pos_credit_balance: string;
      invoice_due_balance: string;
      total_outstanding: string;
    }[];
  };
  expense_breakdown: {
    account_code: string;
    account_name: string;
    total_amount: string;
  }[];
  gst_summary: {
    taxable_sales: string;
    cgst_output: string;
    sgst_output: string;
    igst_output: string;
    total_output_gst: string;
    credit_note_tax_reversed: string;
    net_gst_liability: string;
  };
  trial_balance_check: {
    total_debits: string;
    total_credits: string;
    is_balanced: boolean;
  };
}

// --- Phase 4: AI Assistant & Agent Observability ---
export interface AICardMetric {
  label: string;
  value: string;
}

export interface AIChatCard {
  type: string;
  title: string;
  metrics: AICardMetric[];
  items: Record<string, unknown>[];
}

export interface AIChatResponse {
  run_id: string;
  conversation_id: string;
  reply: string;
  message?: string | null;
  answer?: string | null;
  summary?: string | null;
  text?: string | null;
  final_response?: string | null;
  agents_used: string[];
  cards: AIChatCard[];
  approvals_created: AgentApproval[];
  used_fallback: boolean;
  provider: string;
  total_tokens: number;
  created_at: string;
}

export interface AIStatusResponse {
  configured: boolean;
  provider: string;
  model_name: string;
}

export interface AgentDefinition {
  id: string;
  slug: string;
  name: string;
  description: string;
  allowed_roles: string[];
  is_active: boolean;
}

export interface AgentTaskTrace {
  id: string;
  agent_slug: string;
  status: string;
  input_payload: Record<string, unknown>;
  output_payload: Record<string, unknown> | null;
  started_at: string;
  completed_at: string | null;
}

export interface AgentToolCallTrace {
  id: string;
  agent_task_id: string | null;
  tool_name: string;
  input_args: Record<string, unknown>;
  output_summary: Record<string, unknown> | null;
  duration_ms: number;
  status: string;
  created_at: string;
}

export interface AIUsageRecord {
  id: string;
  provider: string;
  model_name: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  created_at: string;
}

export interface AgentRunDetail {
  id: string;
  business_id: string;
  user_id: string;
  conversation_id: string;
  user_message: string;
  status: "running" | "completed" | "failed";
  selected_agents: string[];
  final_response: string | null;
  error_message: string | null;
  started_at: string;
  completed_at: string | null;
  tasks: AgentTaskTrace[];
  tool_calls: AgentToolCallTrace[];
  usage: AIUsageRecord[];
}

// --- Phase 5: Approvals & Procurement ---
export type ApprovalActionType =
  | "create_purchase_order"
  | "send_marketing_campaign"
  | "adjust_stock";
export type ApprovalStatus = "pending" | "approved" | "rejected" | "executed";
export type PurchaseOrderStatus =
  | "draft"
  | "pending_approval"
  | "approved"
  | "received"
  | "cancelled";

export interface AgentApproval {
  id: string;
  business_id: string;
  agent_run_id: string | null;
  requested_by_agent: string;
  action_type: ApprovalActionType;
  title: string;
  summary: string;
  proposed_payload: Record<string, unknown>;
  status: ApprovalStatus;
  reviewed_by: string | null;
  review_notes: string | null;
  idempotency_key: string;
  executed_entity_type: string | null;
  executed_entity_id: string | null;
  created_at: string;
  reviewed_at: string | null;
}

export interface NotificationEvent {
  id: string;
  business_id: string;
  channel: string;
  recipient_count: number;
  subject: string;
  message_body: string;
  status: string;
  reference_type: string | null;
  reference_id: string | null;
  created_at: string;
}

export interface SupplierProduct {
  id: string;
  business_id: string;
  supplier_id: string;
  supplier_name: string;
  product_id: string;
  product_name: string;
  sku: string;
  supplier_sku: string | null;
  unit_cost: string;
  lead_time_days: number;
  is_preferred: boolean;
  created_at: string;
}

export interface PurchaseOrderItem {
  id: string;
  product_id: string;
  product_name: string;
  sku: string;
  unit_symbol: string;
  quantity: string;
  unit_cost: string;
  tax_rate: string;
  line_total: string;
}

export interface PurchaseOrder {
  id: string;
  business_id: string;
  branch_id: string;
  warehouse_id: string;
  warehouse_name: string;
  supplier_id: string;
  supplier_name: string;
  po_number: string;
  status: PurchaseOrderStatus;
  subtotal: string;
  tax_amount: string;
  total_amount: string;
  notes: string | null;
  approved_by: string | null;
  approved_at: string | null;
  created_by: string;
  created_at: string;
  items: PurchaseOrderItem[];
}
