import {
  CheckCircle2,
  Link2,
  PackageCheck,
  Plus,
  Search,
  Truck,
  X,
} from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { ModalPortal } from "../../components/common/ModalPortal";
import {
  extractErrorMessage,
  inventoryApi,
  partiesApi,
  procurementApi,
} from "../../services/apiClient";
import { useAuthStore } from "../../stores/authStore";
import {
  getTabCache,
  useDashboardCacheStore,
} from "../../stores/dashboardCacheStore";
import type {
  Product,
  PurchaseOrder,
  Supplier,
  SupplierProduct,
} from "../../types/api";
import { formatDateTimeIST, formatINR, formatQty } from "../../utils/format";

export function SuppliersPage() {
  const activeBusinessId = useAuthStore((s) => s.activeBusinessId);
  const setTabCache = useDashboardCacheStore((s) => s.setTabCache);
  const initialCache = getTabCache(activeBusinessId, "suppliers");

  const [tab, setTab] = useState<"suppliers" | "purchase_orders" | "pricing">(
    "suppliers"
  );
  const [suppliers, setSuppliers] = useState<Supplier[]>(
    initialCache?.suppliers ?? []
  );
  const [products, setProducts] = useState<Product[]>(
    initialCache?.products ?? []
  );
  const [purchaseOrders, setPurchaseOrders] = useState<PurchaseOrder[]>(
    initialCache?.purchaseOrders ?? []
  );
  const [selectedSupplierId, setSelectedSupplierId] = useState(
    initialCache?.suppliers?.[0]?.id ?? ""
  );
  const [supplierProducts, setSupplierProducts] = useState<SupplierProduct[]>(
    []
  );

  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(!initialCache);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Add Supplier modal
  const [showAdd, setShowAdd] = useState(false);
  const [name, setName] = useState("");
  const [contactPerson, setContactPerson] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [gstin, setGstin] = useState("");
  const [address, setAddress] = useState("");
  const [saving, setSaving] = useState(false);

  // Link Supplier Pricing state (shared by Manage Products drawer & Supplier Pricing tab)
  const [managingSupplier, setManagingSupplier] = useState<Supplier | null>(null);
  const [linkProductId, setLinkProductId] = useState("");
  const [linkSupplierSku, setLinkSupplierSku] = useState("");
  const [linkUnitCost, setLinkUnitCost] = useState("");
  const [linkLeadDays, setLinkLeadDays] = useState("1");
  const [linkPreferred, setLinkPreferred] = useState(true);
  const [linking, setLinking] = useState(false);
  const [loadingSupplierProducts, setLoadingSupplierProducts] = useState(false);
  const [receivingPoId, setReceivingPoId] = useState<string | null>(null);

  const activeSupplierId = managingSupplier?.id ?? selectedSupplierId;

  const loadData = useCallback(async () => {
    if (!activeBusinessId) return;
    const isDefaultView = !search.trim();
    const cached = isDefaultView
      ? getTabCache(activeBusinessId, "suppliers")
      : undefined;
    if (cached) {
      setSuppliers(cached.suppliers);
      setProducts(cached.products);
      setPurchaseOrders(cached.purchaseOrders);
      setLoading(false);
    } else if (!cached && suppliers.length === 0) {
      setLoading(true);
    }
    setError(null);
    try {
      const [supList, prodList, poList] = await Promise.all([
        partiesApi.listSuppliers(search.trim() || undefined),
        inventoryApi.listProducts(),
        procurementApi.listPurchaseOrders(),
      ]);
      setSuppliers(supList);
      setProducts(prodList);
      setPurchaseOrders(poList);
      if (isDefaultView) {
        setTabCache(activeBusinessId, "suppliers", {
          suppliers: supList,
          products: prodList,
          purchaseOrders: poList,
        });
      }
      if (!selectedSupplierId && supList.length > 0) {
        setSelectedSupplierId(supList[0].id);
      }
      if (!linkProductId && prodList.length > 0) {
        setLinkProductId(prodList[0].id);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeBusinessId, search, selectedSupplierId, linkProductId, setTabCache]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const loadSupplierProducts = useCallback(async (supplierId: string) => {
    if (!supplierId) {
      setSupplierProducts([]);
      return;
    }
    setLoadingSupplierProducts(true);
    try {
      const list = await procurementApi.listSupplierProducts(supplierId);
      setSupplierProducts(list);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoadingSupplierProducts(false);
    }
  }, []);

  useEffect(() => {
    if (managingSupplier) {
      loadSupplierProducts(managingSupplier.id);
    } else if (tab === "pricing" && selectedSupplierId) {
      loadSupplierProducts(selectedSupplierId);
    }
  }, [managingSupplier, tab, selectedSupplierId, loadSupplierProducts]);

  const openManageProducts = (supplier: Supplier) => {
    setError(null);
    setSuccessMsg(null);
    setSelectedSupplierId(supplier.id);
    setLinkSupplierSku("");
    setLinkUnitCost("");
    setLinkLeadDays("1");
    setLinkPreferred(true);
    if (!linkProductId && products.length > 0) {
      setLinkProductId(products[0].id);
    }
    setManagingSupplier(supplier);
  };

  const prefillFromLinkedProduct = (sp: SupplierProduct) => {
    setLinkProductId(sp.product_id);
    setLinkSupplierSku(sp.supplier_sku ?? "");
    setLinkUnitCost(sp.unit_cost);
    setLinkLeadDays(String(sp.lead_time_days));
    setLinkPreferred(sp.is_preferred);
  };

  const handleCreateSupplier = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await partiesApi.createSupplier({
        name,
        contact_person: contactPerson.trim() || undefined,
        phone: phone.trim() || undefined,
        email: email.trim() || undefined,
        gstin: gstin.trim() || undefined,
        address: address.trim() || undefined,
      });
      setShowAdd(false);
      setName("");
      setContactPerson("");
      setPhone("");
      setEmail("");
      setGstin("");
      setAddress("");
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleLinkPrice = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeSupplierId || !linkProductId) return;
    setLinking(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const parsedLead = Number.parseInt(linkLeadDays, 10);
      await procurementApi.linkSupplierProduct(activeSupplierId, {
        product_id: linkProductId,
        supplier_sku: linkSupplierSku.trim() || undefined,
        unit_cost: Number(linkUnitCost).toFixed(2),
        lead_time_days: Number.isNaN(parsedLead) ? 1 : Math.max(0, parsedLead),
        is_preferred: linkPreferred,
      });
      setLinkSupplierSku("");
      setLinkUnitCost("");
      setLinkLeadDays("1");
      setSuccessMsg("Supplier product & pricing saved.");
      await loadSupplierProducts(activeSupplierId);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLinking(false);
    }
  };

  const handleReceivePO = async (po: PurchaseOrder) => {
    setReceivingPoId(po.id);
    setError(null);
    setSuccessMsg(null);
    try {
      const updated = await procurementApi.receivePurchaseOrder(po.id);
      setSuccessMsg(
        `PO ${updated.po_number} marked received and stock added to inventory.`
      );
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setReceivingPoId(null);
    }
  };

  const renderLinkedProductsTable = () => {
    if (loadingSupplierProducts) {
      return (
        <div className="p-8 text-center text-sm text-slate-500">
          Loading linked products...
        </div>
      );
    }
    if (supplierProducts.length === 0) {
      return (
        <div className="p-8 text-center text-sm text-slate-500">
          No products linked to this supplier yet. Use the form to link a
          product and pricing so the Supplier Agent can draft POs.
        </div>
      );
    }
    return (
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
          <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Product Name</th>
              <th className="px-4 py-3">SKU</th>
              <th className="px-4 py-3">Supplier SKU</th>
              <th className="px-4 py-3 text-right">Unit Cost (₹)</th>
              <th className="px-4 py-3 text-right">Lead Time</th>
              <th className="px-4 py-3">Preferred</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {supplierProducts.map((sp) => (
              <tr key={sp.id} className="hover:bg-slate-50/60">
                <td className="px-4 py-3 font-medium text-slate-900">
                  {sp.product_name}
                </td>
                <td className="px-4 py-3 font-mono text-xs text-slate-500">
                  {sp.sku}
                </td>
                <td className="px-4 py-3 font-mono text-xs text-slate-600">
                  {sp.supplier_sku ?? "—"}
                </td>
                <td className="px-4 py-3 text-right font-semibold text-slate-900">
                  {formatINR(sp.unit_cost)}
                </td>
                <td className="px-4 py-3 text-right text-slate-600">
                  {sp.lead_time_days} day(s)
                </td>
                <td className="px-4 py-3">
                  {sp.is_preferred ? (
                    <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                      Preferred
                    </span>
                  ) : (
                    <span className="text-xs text-slate-400">—</span>
                  )}
                </td>
                <td className="px-4 py-3 text-right">
                  <button
                    type="button"
                    onClick={() => prefillFromLinkedProduct(sp)}
                    className="text-xs font-medium text-brand-600 hover:text-brand-700"
                  >
                    Edit
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  };

  const renderLinkProductForm = (showSupplierSelector: boolean) => (
    <form onSubmit={handleLinkPrice} className="space-y-3">
      {showSupplierSelector && (
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">
            Supplier
          </label>
          <select
            value={selectedSupplierId}
            onChange={(e) => setSelectedSupplierId(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {suppliers.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>
      )}
      <div>
        <label className="mb-1 block text-xs font-medium text-slate-700">
          Product *
        </label>
        <select
          value={linkProductId}
          onChange={(e) => setLinkProductId(e.target.value)}
          disabled={products.length === 0}
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          {products.length === 0 ? (
            <option value="">No inventory products available</option>
          ) : (
            products.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.sku})
              </option>
            ))
          )}
        </select>
      </div>
      <div>
        <label className="mb-1 block text-xs font-medium text-slate-700">
          Supplier SKU (optional)
        </label>
        <input
          type="text"
          maxLength={64}
          value={linkSupplierSku}
          onChange={(e) => setLinkSupplierSku(e.target.value)}
          placeholder="e.g. VND-SKU-104"
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">
            Unit Cost (₹) *
          </label>
          <input
            type="number"
            step="0.01"
            min="0"
            required
            value={linkUnitCost}
            onChange={(e) => setLinkUnitCost(e.target.value)}
            placeholder="0.00"
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-700">
            Lead Time (days)
          </label>
          <input
            type="number"
            min="0"
            max="365"
            step="1"
            value={linkLeadDays}
            onChange={(e) => setLinkLeadDays(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
      </div>
      <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
        <input
          type="checkbox"
          checked={linkPreferred}
          onChange={(e) => setLinkPreferred(e.target.checked)}
          className="h-4 w-4 rounded border-slate-300 text-brand-600"
        />
        Set as Preferred Supplier
      </label>
      <button
        type="submit"
        disabled={
          linking || !activeSupplierId || !linkProductId || !linkUnitCost
        }
        className="w-full rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
      >
        {linking ? "Saving..." : "Save Supplier Product"}
      </button>
    </form>
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-bold text-slate-900 sm:text-2xl">
            Suppliers &amp; Procurement
          </h2>
          <p className="text-sm text-slate-500">
            Vendor directory, supplier pricing, and Purchase Order receiving
          </p>
        </div>

        <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:flex-wrap sm:items-center">
          <div className="flex w-full flex-wrap gap-1 rounded-lg border border-slate-200 bg-white p-1 sm:inline-flex sm:w-auto">
            <button
              type="button"
              onClick={() => setTab("suppliers")}
              className={`flex-1 rounded-md px-2.5 py-1.5 text-center text-xs font-medium sm:flex-initial sm:px-3 sm:text-sm ${
                tab === "suppliers"
                  ? "bg-brand-600 text-white"
                  : "text-slate-600"
              }`}
            >
              Directory ({suppliers.length})
            </button>
            <button
              type="button"
              onClick={() => setTab("purchase_orders")}
              className={`flex-1 rounded-md px-2.5 py-1.5 text-center text-xs font-medium sm:flex-initial sm:px-3 sm:text-sm ${
                tab === "purchase_orders"
                  ? "bg-brand-600 text-white"
                  : "text-slate-600"
              }`}
            >
              Purchase Orders ({purchaseOrders.length})
            </button>
            <button
              type="button"
              onClick={() => setTab("pricing")}
              className={`flex-1 rounded-md px-2.5 py-1.5 text-center text-xs font-medium sm:flex-initial sm:px-3 sm:text-sm ${
                tab === "pricing"
                  ? "bg-brand-600 text-white"
                  : "text-slate-600"
              }`}
            >
              Supplier Pricing
            </button>
          </div>

          <button
            type="button"
            onClick={() => setShowAdd(true)}
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-brand-700 sm:w-auto"
          >
            <Plus className="h-4 w-4" />
            Add Supplier
          </button>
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

      {tab === "suppliers" && (
        <>
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search suppliers by name, contact person, or phone..."
              className="w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm shadow-sm focus:border-brand-500 focus:outline-none"
            />
          </div>

          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            {loading ? (
              <div className="p-8 text-center text-sm text-slate-500">
                Loading suppliers...
              </div>
            ) : suppliers.length === 0 ? (
              <div className="p-10 text-center">
                <Truck className="mx-auto h-10 w-10 text-slate-300" />
                <p className="mt-2 text-sm font-medium text-slate-700">
                  No suppliers added yet
                </p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
                  <thead className="bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-3">Supplier</th>
                      <th className="px-4 py-3">Contact Person</th>
                      <th className="px-4 py-3">Phone / Email</th>
                      <th className="px-4 py-3">GSTIN</th>
                      <th className="px-4 py-3">Address</th>
                      <th className="px-4 py-3 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {suppliers.map((s) => (
                      <tr key={s.id} className="hover:bg-slate-50/60">
                        <td className="px-4 py-3 font-semibold text-slate-900">
                          {s.name}
                        </td>
                        <td className="px-4 py-3 text-slate-600">
                          {s.contact_person ?? "—"}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-600">
                          <p>{s.phone ?? "—"}</p>
                          {s.email && (
                            <p className="text-slate-400">{s.email}</p>
                          )}
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-slate-600">
                          {s.gstin ?? "—"}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-500">
                          {s.address ?? "—"}
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => openManageProducts(s)}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-brand-200 bg-brand-50 px-3 py-1.5 text-xs font-semibold text-brand-700 hover:bg-brand-100"
                          >
                            <Link2 className="h-3.5 w-3.5" />
                            Manage Products
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}

      {tab === "purchase_orders" && (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          {purchaseOrders.length === 0 ? (
            <div className="p-10 text-center">
              <PackageCheck className="mx-auto h-10 w-10 text-slate-300" />
              <p className="mt-2 text-sm font-medium text-slate-700">
                No purchase orders yet
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Run &ldquo;Draft Low-Stock PO&rdquo; in AI Assistant and approve
                it in Approvals to create a PO.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {purchaseOrders.map((po) => (
                <div key={po.id} className="p-4 sm:p-5">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-sm font-bold text-slate-900">
                          {po.po_number}
                        </span>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${
                            po.status === "received"
                              ? "bg-emerald-50 text-emerald-700"
                              : "bg-blue-50 text-blue-700"
                          }`}
                        >
                          {po.status}
                        </span>
                      </div>
                      <p className="mt-0.5 text-xs text-slate-500">
                        Supplier: {po.supplier_name} · Warehouse:{" "}
                        {po.warehouse_name} · {formatDateTimeIST(po.created_at)}
                      </p>
                    </div>

                    <div className="flex items-center gap-3">
                      <span className="text-base font-bold text-slate-900">
                        {formatINR(po.total_amount)}
                      </span>
                      {po.status === "approved" && (
                        <button
                          type="button"
                          disabled={receivingPoId === po.id}
                          onClick={() => handleReceivePO(po)}
                          className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                        >
                          {receivingPoId === po.id
                            ? "Receiving..."
                            : "Mark Received"}
                        </button>
                      )}
                    </div>
                  </div>

                  <div className="mt-3 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                    {po.items.map((item) => (
                      <div
                        key={item.id}
                        className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs"
                      >
                        <span className="font-medium text-slate-800">
                          {item.product_name} ({formatQty(item.quantity)}{" "}
                          {item.unit_symbol})
                        </span>
                        <span className="font-semibold text-slate-900">
                          {formatINR(item.line_total)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === "pricing" && (
        <div className="grid gap-5 lg:grid-cols-12">
          <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-4">
            <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <Link2 className="h-4 w-4 text-brand-600" />
              Link Product Pricing
            </h3>
            {renderLinkProductForm(true)}
          </div>

          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm lg:col-span-8">
            {renderLinkedProductsTable()}
          </div>
        </div>
      )}

      {managingSupplier && (
        <ModalPortal>
          <div className="fixed inset-0 z-[100] !m-0 flex justify-end bg-slate-900/50 backdrop-blur-[2px]">
            <div className="relative z-[101] flex h-full w-full max-w-3xl flex-col bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
              <div>
                <h3 className="text-lg font-bold text-slate-900">
                  Manage Products — {managingSupplier.name}
                </h3>
                <p className="text-xs text-slate-500">
                  Link inventory products, supplier SKUs, unit costs, and
                  preferred vendor status
                </p>
              </div>
              <button
                type="button"
                onClick={() => setManagingSupplier(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                aria-label="Close drawer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="flex-1 space-y-6 overflow-y-auto p-6">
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

              <div>
                <h4 className="mb-2 text-sm font-bold text-slate-900">
                  Linked Products ({supplierProducts.length})
                </h4>
                <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
                  {renderLinkedProductsTable()}
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-5">
                <h4 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-900">
                  <Link2 className="h-4 w-4 text-brand-600" />
                  Link New Product
                </h4>
                {renderLinkProductForm(false)}
              </div>
            </div>
          </div>
        </div>
        </ModalPortal>
      )}

      {showAdd && (
        <ModalPortal>
          <div className="fixed inset-0 z-[100] !m-0 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4">
            <div className="relative z-[101] max-h-[90vh] w-full max-w-md overflow-y-auto rounded-xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900">Add Supplier</h3>
              <button
                type="button"
                onClick={() => setShowAdd(false)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCreateSupplier} className="space-y-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Supplier Name *
                </label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Shree Ganesh Wholesale"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Contact Person
                </label>
                <input
                  type="text"
                  value={contactPerson}
                  onChange={(e) => setContactPerson(e.target.value)}
                  placeholder="Maheshbhai"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Phone
                  </label>
                  <input
                    type="tel"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">
                    Email
                  </label>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  GSTIN (optional)
                </label>
                <input
                  type="text"
                  maxLength={15}
                  value={gstin}
                  onChange={(e) => setGstin(e.target.value.toUpperCase())}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm uppercase"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Address
                </label>
                <textarea
                  rows={2}
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setShowAdd(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white"
                >
                  {saving ? "Saving..." : "Save Supplier"}
                </button>
              </div>
            </form>
          </div>
        </div>
        </ModalPortal>
      )}
    </div>
  );
}
