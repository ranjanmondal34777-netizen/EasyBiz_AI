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
