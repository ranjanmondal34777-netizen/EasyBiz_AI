import { formatINR } from "./format";

export function formatWhatsAppPhone(phone?: string | null): string {
  if (!phone) return "";
  const digits = phone.replace(/\D/g, "");
  if (digits.length === 10) return `91${digits}`;
  return digits;
}

export function buildWhatsAppReminderUrl(params: {
  customerName: string;
  customerPhone?: string | null;
  pendingAmount: string | number;
  storeName?: string | null;
  storeUpiId?: string | null;
}): string {
  const lines = [
    `Namaste ${params.customerName},`,
    "",
    `Friendly payment reminder from *${params.storeName || "our store"}*: your current pending Khata balance is *${formatINR(
      params.pendingAmount
    )}*.`,
    params.storeUpiId
      ? `You can pay conveniently via UPI ID: *${params.storeUpiId}*`
      : null,
    "",
    "Please let us know once paid. Thank you!",
  ].filter((line): line is string => line !== null);

  const waPhone = formatWhatsAppPhone(params.customerPhone);
  const baseUrl = waPhone ? `https://wa.me/${waPhone}` : "https://wa.me/";
  return `${baseUrl}?text=${encodeURIComponent(lines.join("\n"))}`;
}

export function openWhatsAppPaymentReminder(params: {
  customerName: string;
  customerPhone?: string | null;
  pendingAmount: string | number;
  storeName?: string | null;
  storeUpiId?: string | null;
}): void {
  const url = buildWhatsAppReminderUrl(params);
  window.open(url, "_blank", "noopener,noreferrer");
}
