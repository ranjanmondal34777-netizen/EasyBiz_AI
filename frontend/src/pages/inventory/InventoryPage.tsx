import {
  AlertTriangle,
  ArrowUpDown,
  Calendar,
  CheckCircle2,
  FolderPlus,
  Package,
  Pencil,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";

import { ModalPortal } from "../../components/common/ModalPortal";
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
import type {
  Category,
  Product,
  Unit,
  Warehouse,
  WriteOffReason,
} from "../../types/api";
import { formatINR, formatQty } from "../../utils/format";

export function InventoryPage() {
  const activeBusinessId = useAuthStore((s) => s.activeBusinessId);
  const businesses = useAuthStore((s) => s.businesses);
  const activeBusiness = businesses.find((b) => b.id === activeBusinessId);
  const isCashier = activeBusiness?.role === "cashier";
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
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [expiringSoonOnly, setExpiringSoonOnly] = useState(false);
  const [loading, setLoading] = useState(!initialCache);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Adjust / Write-Off drawer mode
  const [drawerMode, setDrawerMode] = useState<"write_off" | "adjust">(
    "write_off"
  );
  const [woQty, setWoQty] = useState("1");
  const [woReason, setWoReason] = useState<WriteOffReason>("damaged");
  const [woNotes, setWoNotes] = useState("");

  // Add / Edit Product modal state
  const [showAddProduct, setShowAddProduct] = useState(false);
  const [editingProduct, setEditingProduct] = useState<Product | null>(null);
  const [prodName, setProdName] = useState("");
  const [prodSku, setProdSku] = useState("");
  const [prodBarcode, setProdBarcode] = useState("");
  const [prodBatchNumber, setProdBatchNumber] = useState("");
  const [prodExpiryDate, setProdExpiryDate] = useState("");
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

  useEffect(() => {
    const trimmed = search.trim();
    if (!trimmed) {
      setDebouncedSearch("");
      return;
    }
    const timer = window.setTimeout(() => setDebouncedSearch(trimmed), 250);
    return () => window.clearTimeout(timer);
  }, [search]);

  const loadData = useCallback(async () => {
    if (!activeBusinessId) return;
    const isDefaultView = !debouncedSearch && !lowStockOnly && !expiringSoonOnly;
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
      const needCategories = !cached?.categories?.length && categories.length === 0;
      const needUnits = !cached?.units?.length && units.length === 0;
      const needWarehouses = !cached?.warehouses?.length && warehouses.length === 0;

      const [prods, cats, unitList, whList] = await Promise.all([
        inventoryApi.listProducts({
          search: debouncedSearch || undefined,
          low_stock: lowStockOnly || undefined,
          expiring_soon: expiringSoonOnly || undefined,
        }),
        needCategories ? catalogApi.listCategories() : Promise.resolve(categories),
        needUnits ? catalogApi.listUnits() : Promise.resolve(units),
        needWarehouses ? inventoryApi.listWarehouses() : Promise.resolve(warehouses),
      ]);
      setProducts(prods);
      if (needCategories) setCategories(cats);
      if (needUnits) setUnits(unitList);
      if (needWarehouses) setWarehouses(whList);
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
  }, [
    activeBusinessId,
    debouncedSearch,
    lowStockOnly,
    expiringSoonOnly,
    prodUnitId,
    adjWarehouseId,
    setTabCache,
  ]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const displayedProducts = useMemo(() => {
    const q = search.trim().toLowerCase();
    return products.filter((p) => {
      if (lowStockOnly && !p.is_low_stock) return false;
      if (expiringSoonOnly && !p.is_expired && !p.is_expiring_soon) return false;
      if (!q) return true;
      return (
        p.name.toLowerCase().includes(q) ||
        p.sku.toLowerCase().includes(q) ||
        (p.barcode && p.barcode.toLowerCase().includes(q)) ||
        (p.batch_number && p.batch_number.toLowerCase().includes(q))
      );
    });
  }, [products, search, lowStockOnly, expiringSoonOnly]);

  const openAddProductModal = () => {
    setEditingProduct(null);
    setProdName("");
    setProdSku("");
    setProdBarcode("");
    setProdBatchNumber("");
    setProdExpiryDate("");
    setProdCategoryId("");
    const pcs = units.find((u) => u.symbol === "pcs") ?? units[0];
    setProdUnitId(pcs?.id ?? "");
    setProdCost("0.00");
    setProdPrice("");
    setProdTax("0.00");
    setProdReorder("5");
    setProdOpeningStock("0");
    setShowAddProduct(true);
  };

  const openEditProductModal = (prod: Product) => {
    setEditingProduct(prod);
    setProdName(prod.name);
    setProdSku(prod.sku);
    setProdBarcode(prod.barcode ?? "");
    setProdBatchNumber(prod.batch_number ?? "");
    setProdExpiryDate(prod.expiry_date ?? "");
    setProdCategoryId(prod.category_id ?? "");
    setProdUnitId(prod.unit_id ?? "");
    setProdCost(prod.cost_price);
    setProdPrice(prod.selling_price);
    setProdTax(prod.tax_rate);
    setProdReorder(prod.reorder_level);
    setProdOpeningStock(prod.current_stock);
    setShowAddProduct(true);
  };

  const handleSaveProduct = async (e: FormEvent) => {
    e.preventDefault();
    setSavingProduct(true);
    setError(null);
    setSuccessMsg(null);
    try {
      if (editingProduct) {
        await inventoryApi.updateProduct(editingProduct.id, {
          name: prodName,
          sku: prodSku,
          barcode: prodBarcode.trim() || null,
          batch_number: prodBatchNumber.trim() || null,
          expiry_date: prodExpiryDate || null,
          category_id: prodCategoryId || null,
          unit_id: prodUnitId || null,
          cost_price: prodCost || "0.00",
          selling_price: prodPrice,
          tax_rate: prodTax || "0.00",
          reorder_level: prodReorder || "0",
        });
        setSuccessMsg(`Updated ${prodName}.`);
      } else {
        await inventoryApi.createProduct({
          name: prodName,
          sku: prodSku,
          barcode: prodBarcode.trim() || undefined,
          batch_number: prodBatchNumber.trim() || null,
          expiry_date: prodExpiryDate || null,
          category_id: prodCategoryId || null,
          unit_id: prodUnitId || null,
          cost_price: prodCost || "0.00",
          selling_price: prodPrice,
          tax_rate: prodTax || "0.00",
          reorder_level: prodReorder || "0",
          opening_stock: prodOpeningStock || "0",
        });
        setSuccessMsg(`Added ${prodName} to inventory.`);
      }
      setShowAddProduct(false);
      setEditingProduct(null);
      setProdName("");
      setProdSku("");
      setProdBarcode("");
      setProdBatchNumber("");
      setProdExpiryDate("");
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
    const targetProduct = adjustProduct;
    setSavingAdj(true);
    setError(null);
    setSuccessMsg(null);
    try {
      await inventoryApi.recordMovement({
        product_id: targetProduct.id,
        warehouse_id: adjWarehouseId || null,
        movement_type: adjType,
        quantity_delta: adjDelta,
        notes: adjNotes,
      });
      const deltaNum = Number(adjDelta);
      if (Number.isFinite(deltaNum)) {
        setProducts((prev) =>
          prev.map((p) => {
            if (p.id !== targetProduct.id) return p;
            const nextQty = Math.max(0, Number(p.current_stock) + deltaNum);
            return {
              ...p,
              current_stock: nextQty.toFixed(3),
              is_low_stock: nextQty <= Number(p.reorder_level),
            };
          })
        );
      }
      await loadData();
      setSuccessMsg(`Stock movement recorded for ${targetProduct.name}.`);
      setAdjustProduct(null);
      setAdjDelta("");
      setAdjNotes("");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSavingAdj(false);
    }
  };

  const handleWriteOff = async (e: FormEvent) => {
    e.preventDefault();
    if (!adjustProduct) return;
    const targetProduct = adjustProduct;
    setSavingAdj(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const res = await inventoryApi.writeOff({
        product_id: targetProduct.id,
        warehouse_id: adjWarehouseId || null,
        quantity: woQty,
        reason: woReason,
        notes: woNotes.trim() || undefined,
      });
      setProducts((prev) =>
        prev.map((p) => {
          if (p.id !== targetProduct.id) return p;
          const nextQty = Number(res.new_quantity);
          return {
            ...p,
            current_stock: res.new_quantity,
            is_low_stock:
              Number.isFinite(nextQty) && nextQty <= Number(p.reorder_level),
          };
        })
      );
      await loadData();
      setSuccessMsg(
        `Wrote off ${woQty} ${targetProduct.unit_symbol} of ${targetProduct.name} (${woReason}); logged ${formatINR(
          res.loss_amount
        )} inventory loss expense.`
      );
      setAdjustProduct(null);
      setWoQty("1");
      setWoNotes("");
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
          {isCashier ? (
            <span className="inline-flex items-center rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-600">
              Read-Only Stock Lookup
            </span>
          ) : (
            <>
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
                onClick={openAddProductModal}
                className="inline-flex items-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-brand-700"
              >
                <Plus className="h-4 w-4" />
                Add Product
              </button>
            </>
          )}
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}
      {successMsg && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          {successMsg}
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
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex cursor-pointer items-center gap-2 text-sm font-medium text-slate-700">
            <input
              type="checkbox"
              checked={lowStockOnly}
              onChange={(e) => setLowStockOnly(e.target.checked)}
              className="h-4 w-4 rounded border-slate-300 text-brand-600"
            />
            Low-stock alerts only
          </label>
          <button
            type="button"
            onClick={() => setExpiringSoonOnly((prev) => !prev)}
            aria-pressed={expiringSoonOnly}
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-semibold transition ${
              expiringSoonOnly
                ? "border-amber-400 bg-amber-100 text-amber-900 shadow-sm"
                : "border-slate-300 bg-slate-50 text-slate-700 hover:bg-amber-50 hover:text-amber-800"
            }`}
          >
            <Calendar className="h-3.5 w-3.5" />
            Expiring Soon (≤ 15 days)
          </button>
        </div>
      </div>

      {/* Product Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">
            Loading inventory...
          </div>
        ) : displayedProducts.length === 0 ? (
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
                  {!isCashier && <th className="px-4 py-3 text-right">Action</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {displayedProducts.map((prod) => (
                  <tr key={prod.id} className="hover:bg-slate-50/60">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-900">{prod.name}</p>
                      <p className="text-xs text-slate-500">
                        Tax: {prod.tax_rate}% · Cost: {formatINR(prod.cost_price)}
                        {prod.batch_number ? ` · Batch: ${prod.batch_number}` : ""}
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
                      <div className="flex flex-wrap items-center gap-1.5">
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
                        {prod.is_expired ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-semibold text-red-700">
                            Expired {Math.abs(prod.days_to_expiry ?? 0)}d ago
                          </span>
                        ) : prod.is_expiring_soon ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                            Expires in {prod.days_to_expiry ?? 0}d
                          </span>
                        ) : prod.expiry_date ? (
                          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                            Fresh · {prod.expiry_date}
                          </span>
                        ) : null}
                      </div>
                    </td>
                    {!isCashier && (
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center justify-end gap-1.5">
                          <button
                            type="button"
                            onClick={() => openEditProductModal(prod)}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                            title="Edit Product & Batch / Expiry"
                          >
                            <Pencil className="h-3 w-3" />
                            Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setAdjustProduct(prod);
                              setDrawerMode("write_off");
                              setWoQty("1");
                              setWoReason("damaged");
                              setWoNotes("");
                              setAdjType("purchase_in");
                              setAdjDelta("");
                              setAdjNotes("");
                            }}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-[#FFF4E0]"
                          >
                            <ArrowUpDown className="h-3.5 w-3.5" />
                            Write Off / Adjust Stock
                          </button>
                        </div>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add Category Modal */}
      {showAddCategory && (
        <ModalPortal>
          <div className="fixed inset-0 z-[100] !m-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4">
            <div className="relative z-[101] max-h-[90vh] w-full max-w-sm overflow-y-auto rounded-xl bg-white p-5 shadow-xl">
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
        </ModalPortal>
      )}

      {/* Add / Edit Product Modal */}
      {showAddProduct && (
        <ModalPortal>
          <div className="fixed inset-0 z-[100] !m-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4">
            <div className="relative z-[101] max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900">
                {editingProduct ? `Edit ${editingProduct.name}` : "Add Product"}
              </h3>
              <button
                type="button"
                onClick={() => {
                  setShowAddProduct(false);
                  setEditingProduct(null);
                }}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSaveProduct} className="space-y-3.5">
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
                {!editingProduct && (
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
                )}
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Batch Number (optional)
                  </label>
                  <input
                    type="text"
                    value={prodBatchNumber}
                    onChange={(e) => setProdBatchNumber(e.target.value)}
                    placeholder="e.g., OIL-B2612"
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Expiry Date (optional)
                  </label>
                  <input
                    type="date"
                    value={prodExpiryDate}
                    onChange={(e) => setProdExpiryDate(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => {
                    setShowAddProduct(false);
                    setEditingProduct(null);
                  }}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={savingProduct}
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
                >
                  {savingProduct
                    ? editingProduct
                      ? "Saving..."
                      : "Adding..."
                    : editingProduct
                      ? "Save Changes"
                      : "Create Product"}
                </button>
              </div>
            </form>
          </div>
        </div>
        </ModalPortal>
      )}

      {/* Write Off / Adjust Stock Drawer */}
      {adjustProduct && (
        <ModalPortal>
          <div className="fixed inset-0 z-[100] !m-0 flex justify-end bg-slate-900/50 backdrop-blur-[2px]">
            <div className="relative z-[101] flex h-full w-full max-w-md flex-col overflow-y-auto bg-white p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between border-b border-slate-200 pb-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900">
                  Write Off / Adjust Stock
                </h3>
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

            <div className="mb-4 grid grid-cols-2 rounded-xl bg-[#FFF4E0] p-1">
              <button
                type="button"
                onClick={() => setDrawerMode("write_off")}
                className={`rounded-lg py-2 text-xs font-bold transition ${
                  drawerMode === "write_off"
                    ? "bg-[#24123A] text-white shadow-sm"
                    : "text-[#24123A]/80 hover:bg-white/70"
                }`}
              >
                Write Off Loss
              </button>
              <button
                type="button"
                onClick={() => setDrawerMode("adjust")}
                className={`rounded-lg py-2 text-xs font-bold transition ${
                  drawerMode === "adjust"
                    ? "bg-[#24123A] text-white shadow-sm"
                    : "text-[#24123A]/80 hover:bg-white/70"
                }`}
              >
                Restock / Adjust
              </button>
            </div>

            {drawerMode === "write_off" ? (
              <form onSubmit={handleWriteOff} className="space-y-4">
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
                    Write-Off Reason *
                  </label>
                  <select
                    value={woReason}
                    onChange={(e) =>
                      setWoReason(e.target.value as WriteOffReason)
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium"
                  >
                    <option value="damaged">Damaged (Leaked / Torn)</option>
                    <option value="expired">Expired</option>
                    <option value="shrinkage">Shrinkage / Spoilage</option>
                  </select>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Quantity to Write Off ({adjustProduct.unit_symbol}) *
                  </label>
                  <input
                    type="number"
                    step="0.001"
                    min="0.001"
                    max={adjustProduct.current_stock}
                    required
                    value={woQty}
                    onChange={(e) => setWoQty(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-semibold tabular-nums"
                  />
                  <p className="mt-1 text-xs text-slate-500">
                    Logs an inventory loss expense in Finance &amp; Ledger:{" "}
                    <strong>
                      {formatINR(
                        (Number(woQty) || 0) *
                          (Number(adjustProduct.cost_price) > 0
                            ? Number(adjustProduct.cost_price)
                            : Number(adjustProduct.selling_price))
                      )}
                    </strong>
                  </p>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Notes (optional)
                  </label>
                  <textarea
                    rows={2}
                    value={woNotes}
                    onChange={(e) => setWoNotes(e.target.value)}
                    placeholder="e.g. Leaked pouch / expired shelf stock"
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
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#9F1239] px-4 py-2 text-sm font-semibold text-white hover:bg-[#881337] disabled:opacity-60"
                  >
                    <Trash2 className="h-4 w-4" />
                    {savingAdj ? "Recording..." : "Record Write-Off"}
                  </button>
                </div>
              </form>
            ) : (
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
                    placeholder="Supplier delivery #INV-202, or stock count adjustment"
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
            )}
          </div>
        </div>
        </ModalPortal>
      )}
    </div>
  );
}
