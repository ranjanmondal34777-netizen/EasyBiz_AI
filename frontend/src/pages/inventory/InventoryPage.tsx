import {
  AlertTriangle,
  ArrowUpDown,
  FolderPlus,
  Package,
  Plus,
  Search,
  X,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";

import {
  catalogApi,
  extractErrorMessage,
  inventoryApi,
} from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import {
  getTabCache,
  useDashboardCacheStore,
} from "../../stores/dashboardCacheStore";
import type { Category, Product, Unit, Warehouse } from "../../types/api";
import { formatINR, formatQty } from "../../utils/format";

export function InventoryPage() {
  const activeBusinessId = useAuthStore((s) => s.activeBusinessId);
  const setTabCache = useDashboardCacheStore((s) => s.setTabCache);
  const initialCache = getTabCache(activeBusinessId, "inventory");

  const [products, setProducts] = useState<Product[]>(
    initialCache?.products ?? []
  );
  const [categories, setCategories] = useState<Category[]>(
    initialCache?.categories ?? []
  );
  const [units, setUnits] = useState<Unit[]>(initialCache?.units ?? []);
  const [warehouses, setWarehouses] = useState<Warehouse[]>(
    initialCache?.warehouses ?? []
  );

  const [search, setSearch] = useState("");
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [loading, setLoading] = useState(!initialCache);
  const [error, setError] = useState<string | null>(null);

  // Add Product modal state
  const [showAddProduct, setShowAddProduct] = useState(false);
  const [prodName, setProdName] = useState("");
  const [prodSku, setProdSku] = useState("");
  const [prodBarcode, setProdBarcode] = useState("");
  const [prodCategoryId, setProdCategoryId] = useState("");
  const [prodUnitId, setProdUnitId] = useState("");
  const [prodCost, setProdCost] = useState("0.00");
  const [prodPrice, setProdPrice] = useState("");
  const [prodTax, setProdTax] = useState("0.00");
  const [prodReorder, setProdReorder] = useState("5");
  const [prodOpeningStock, setProdOpeningStock] = useState("0");
  const [savingProduct, setSavingProduct] = useState(false);

  // Quick Add Category modal
  const [showAddCategory, setShowAddCategory] = useState(false);
  const [catName, setCatName] = useState("");
  const [savingCategory, setSavingCategory] = useState(false);

  // Adjust Stock drawer
  const [adjustProduct, setAdjustProduct] = useState<Product | null>(null);
  const [adjWarehouseId, setAdjWarehouseId] = useState("");
  const [adjType, setAdjType] = useState<
    "purchase_in" | "adjustment" | "opening_stock"
  >("purchase_in");
  const [adjDelta, setAdjDelta] = useState("");
  const [adjNotes, setAdjNotes] = useState("");
  const [savingAdj, setSavingAdj] = useState(false);

  const loadData = useCallback(async () => {
    if (!activeBusinessId) return;
    const isDefaultView = !search.trim() && !lowStockOnly;
    const cached = isDefaultView
      ? getTabCache(activeBusinessId, "inventory")
      : undefined;
    if (cached) {
      setProducts(cached.products);
      setCategories(cached.categories);
      setUnits(cached.units);
      setWarehouses(cached.warehouses);
      setLoading(false);
    } else if (!isDefaultView && products.length === 0) {
      setLoading(true);
    } else if (!cached && products.length === 0) {
      setLoading(true);
    }
    setError(null);
    try {
      const [prods, cats, unitList, whList] = await Promise.all([
        inventoryApi.listProducts({
          search: search.trim() || undefined,
          low_stock: lowStockOnly || undefined,
        }),
        catalogApi.listCategories(),
        catalogApi.listUnits(),
        inventoryApi.listWarehouses(),
      ]);
      setProducts(prods);
      setCategories(cats);
      setUnits(unitList);
      setWarehouses(whList);
      if (isDefaultView) {
        setTabCache(activeBusinessId, "inventory", {
          products: prods,
          categories: cats,
          units: unitList,
          warehouses: whList,
        });
      }
      if (!prodUnitId && unitList.length > 0) {
        const pcs = unitList.find((u) => u.symbol === "pcs") ?? unitList[0];
        setProdUnitId(pcs.id);
      }
      if (!adjWarehouseId && whList.length > 0) {
        setAdjWarehouseId(whList[0].id);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeBusinessId, search, lowStockOnly, prodUnitId, adjWarehouseId, setTabCache]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreateProduct = async (e: FormEvent) => {
    e.preventDefault();
    setSavingProduct(true);
    setError(null);
    try {
      await inventoryApi.createProduct({
        name: prodName,
        sku: prodSku,
        barcode: prodBarcode.trim() || undefined,
        category_id: prodCategoryId || null,
        unit_id: prodUnitId || null,
        cost_price: prodCost || "0.00",
        selling_price: prodPrice,
        tax_rate: prodTax || "0.00",
        reorder_level: prodReorder || "0",
        opening_stock: prodOpeningStock || "0",
      });
      setShowAddProduct(false);
      setProdName("");
      setProdSku("");
      setProdBarcode("");
      setProdPrice("");
      setProdOpeningStock("0");
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSavingProduct(false);
    }
  };

  const handleCreateCategory = async (e: FormEvent) => {
    e.preventDefault();
    setSavingCategory(true);
    setError(null);
    try {
      const created = await catalogApi.createCategory({ name: catName });
      setCatName("");
      setShowAddCategory(false);
      await loadData();
      setProdCategoryId(created.id);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSavingCategory(false);
    }
  };

  const handleAdjustStock = async (e: FormEvent) => {
    e.preventDefault();
    if (!adjustProduct) return;
    setSavingAdj(true);
    setError(null);
    try {
      await inventoryApi.recordMovement({
        product_id: adjustProduct.id,
        warehouse_id: adjWarehouseId || null,
        movement_type: adjType,
        quantity_delta: adjDelta,
        notes: adjNotes,
      });
      setAdjustProduct(null);
      setAdjDelta("");
      setAdjNotes("");
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSavingAdj(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900 sm:text-2xl">
            Inventory & Catalog
          </h2>
          <p className="text-sm text-slate-500">
            Products, categories, stock balances, and immutable movement ledger
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setShowAddCategory(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <FolderPlus className="h-4 w-4" />
            Add Category
          </button>
          <button
            type="button"
            onClick={() => setShowAddProduct(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-brand-700"
          >
            <Plus className="h-4 w-4" />
            Add Product
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Search & Low Stock Filter */}
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-3.5 shadow-sm sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by product name, SKU, or barcode..."
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
          />
        </div>
        <label className="flex cursor-pointer items-center gap-2 text-sm font-medium text-slate-700">
          <input
            type="checkbox"
            checked={lowStockOnly}
            onChange={(e) => setLowStockOnly(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-brand-600"
          />
          Low-stock alerts only
        </label>
      </div>

      {/* Product Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">
            Loading inventory...
          </div>
        ) : products.length === 0 ? (
          <div className="p-10 text-center">
            <Package className="mx-auto h-10 w-10 text-slate-300" />
            <p className="mt-2 text-sm font-medium text-slate-700">
              No products found
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Add your first product to start tracking stock and recording sales.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Product</th>
                  <th className="px-4 py-3">SKU / Barcode</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3 text-right">Selling Price</th>
                  <th className="px-4 py-3 text-right">Stock</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {products.map((prod) => (
                  <tr key={prod.id} className="hover:bg-slate-50/60">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{prod.name}</p>
                      <p className="text-xs text-slate-500">
                        Tax: {prod.tax_rate}% · Cost: {formatINR(prod.cost_price)}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      <p className="font-mono text-xs">{prod.sku}</p>
                      {prod.barcode && (
                        <p className="font-mono text-[11px] text-slate-400">
                          {prod.barcode}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {prod.category_name ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-right font-semibold text-slate-900">
                      {formatINR(prod.selling_price)}
                    </td>
                    <td className="px-4 py-3 text-right font-medium text-slate-900">
                      {formatQty(prod.current_stock)} {prod.unit_symbol}
                    </td>
                    <td className="px-4 py-3">
                      {prod.is_low_stock ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700">
                          <AlertTriangle className="h-3 w-3" />
                          Low Stock (≤ {formatQty(prod.reorder_level)})
                        </span>
                      ) : (
                        <span className="inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                          In Stock
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => {
                          setAdjustProduct(prod);
                          setAdjType("purchase_in");
                          setAdjDelta("");
                          setAdjNotes("");
                        }}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                      >
                        <ArrowUpDown className="h-3.5 w-3.5" />
                        Adjust Stock
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add Category Modal */}
      {showAddCategory && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="w-full max-w-sm rounded-xl bg-white p-5 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-bold text-slate-900">New Category</h3>
              <button
                type="button"
                onClick={() => setShowAddCategory(false)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleCreateCategory} className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Category name
                </label>
                <input
                  type="text"
                  required
                  value={catName}
                  onChange={(e) => setCatName(e.target.value)}
                  placeholder="Dairy & Beverages"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowAddCategory(false)}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingCategory}
                  className="rounded-lg bg-brand-600 px-3.5 py-1.5 text-sm font-semibold text-white"
                >
                  {savingCategory ? "Saving..." : "Save"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Add Product Modal */}
      {showAddProduct && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900">Add Product</h3>
              <button
                type="button"
                onClick={() => setShowAddProduct(false)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCreateProduct} className="space-y-3.5">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Product name *
                </label>
                <input
                  type="text"
                  required
                  value={prodName}
                  onChange={(e) => setProdName(e.target.value)}
                  placeholder="Aashirvaad Atta 5kg"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    SKU *
                  </label>
                  <input
                    type="text"
                    required
                    value={prodSku}
                    onChange={(e) => setProdSku(e.target.value)}
                    placeholder="ATTA-5KG"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Barcode (optional)
                  </label>
                  <input
                    type="text"
                    value={prodBarcode}
                    onChange={(e) => setProdBarcode(e.target.value)}
                    placeholder="8901725123456"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Category
                  </label>
                  <select
                    value={prodCategoryId}
                    onChange={(e) => setProdCategoryId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Uncategorized</option>
                    {categories.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Unit *
                  </label>
                  <select
                    value={prodUnitId}
                    onChange={(e) => setProdUnitId(e.target.value)}
                    required
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    {units.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name} ({u.symbol})
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Cost Price (₹)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    value={prodCost}
                    onChange={(e) => setProdCost(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Selling Price (₹) *
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    required
                    value={prodPrice}
                    onChange={(e) => setProdPrice(e.target.value)}
                    placeholder="250.00"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Tax Rate (%)
                  </label>
                  <input
                    type="number"
                    step="0.01"
                    min="0"
                    max="100"
                    value={prodTax}
                    onChange={(e) => setProdTax(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Reorder Level
                  </label>
                  <input
                    type="number"
                    step="0.001"
                    min="0"
                    value={prodReorder}
                    onChange={(e) => setProdReorder(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Opening Stock
                  </label>
                  <input
                    type="number"
                    step="0.001"
                    min="0"
                    value={prodOpeningStock}
                    onChange={(e) => setProdOpeningStock(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setShowAddProduct(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingProduct}
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
                >
                  {savingProduct ? "Adding..." : "Create Product"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Adjust Stock Drawer */}
      {adjustProduct && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40">
          <div className="flex h-full w-full max-w-md flex-col bg-white p-6 shadow-2xl">
            <div className="mb-5 flex items-center justify-between border-b border-slate-200 pb-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900">Adjust Stock</h3>
                <p className="text-xs text-slate-500">
                  {adjustProduct.name} · Current:{" "}
                  {formatQty(adjustProduct.current_stock)}{" "}
                  {adjustProduct.unit_symbol}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setAdjustProduct(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleAdjustStock} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Warehouse
                </label>
                <select
                  value={adjWarehouseId}
                  onChange={(e) => setAdjWarehouseId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {warehouses.map((w) => (
                    <option key={w.id} value={w.id}>
                      {w.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Movement Type
                </label>
                <select
                  value={adjType}
                  onChange={(e) =>
                    setAdjType(
                      e.target.value as
                        | "purchase_in"
                        | "adjustment"
                        | "opening_stock"
                    )
                  }
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="purchase_in">Purchase / Stock In (+)</option>
                  <option value="adjustment">Manual Adjustment (+/-)</option>
                  <option value="opening_stock">Opening Stock (+)</option>
                </select>
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Quantity Change ({adjustProduct.unit_symbol})
                </label>
                <input
                  type="number"
                  step="0.001"
                  required
                  value={adjDelta}
                  onChange={(e) => setAdjDelta(e.target.value)}
                  placeholder="e.g. 25 or -2"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Mandatory Reason / Notes *
                </label>
                <textarea
                  rows={3}
                  required
                  minLength={2}
                  value={adjNotes}
                  onChange={(e) => setAdjNotes(e.target.value)}
                  placeholder="Supplier delivery #INV-202, or damaged stock write-off"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setAdjustProduct(null)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingAdj}
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
                >
                  {savingAdj ? "Recording..." : "Record Movement"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
