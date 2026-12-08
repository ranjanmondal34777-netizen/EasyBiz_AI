import type { Product } from "../types/api";

const CACHE_TTL_MS = 5 * 60 * 1000;

interface CachedEntry {
  products: Product[];
  cachedAt: number;
}

const memoryCache = new Map<string, CachedEntry>();

function storageKey(businessId: string): string {
  return `easybiz_catalog_${businessId}`;
}

export function readCatalogCache(businessId: string): Product[] | null {
  const mem = memoryCache.get(businessId);
  if (mem && Date.now() - mem.cachedAt < CACHE_TTL_MS) {
    return mem.products;
  }
  try {
    const raw = sessionStorage.getItem(storageKey(businessId));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as CachedEntry;
    if (
      Array.isArray(parsed?.products) &&
      typeof parsed?.cachedAt === "number" &&
      Date.now() - parsed.cachedAt < CACHE_TTL_MS
    ) {
      memoryCache.set(businessId, parsed);
      return parsed.products;
    }
  } catch {
    // Ignore storage errors
  }
  return null;
}

export function writeCatalogCache(
  businessId: string,
  products: Product[]
): void {
  const entry: CachedEntry = { products, cachedAt: Date.now() };
  memoryCache.set(businessId, entry);
  try {
    sessionStorage.setItem(storageKey(businessId), JSON.stringify(entry));
  } catch {
    // Ignore storage quota errors
  }
}

export function invalidateCatalogCache(businessId?: string | null): void {
  if (!businessId) {
    memoryCache.clear();
    return;
  }
  memoryCache.delete(businessId);
  try {
    sessionStorage.removeItem(storageKey(businessId));
  } catch {
    // Ignore
  }
}
