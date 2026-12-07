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
  address?: string;
  default_branch_name: string;
  branch_address?: string;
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
  barcode?: string;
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
