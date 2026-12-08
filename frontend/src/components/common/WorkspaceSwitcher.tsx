import { ChevronDown, Plus, Store } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { useAuthStore } from "../../stores/authStore";

export function WorkspaceSwitcher() {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const { businesses, activeBusinessId, setActiveBusinessId } = useAuthStore();

  const activeBusiness = businesses.find((b) => b.id === activeBusinessId);

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="flex w-full items-center justify-between gap-2 rounded-2xl border border-[#24123A]/10 bg-white px-3.5 py-2.5 text-left text-sm shadow-sm transition hover:border-[#24123A]/30"
      >
        <div className="flex min-w-0 items-center gap-2.5">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#FFF4E0] text-[#1F7A5A]">
            <Store className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <p className="truncate text-xs font-bold text-[#24123A]">
              {activeBusiness ? activeBusiness.name : "Select Workspace"}
            </p>
            <p className="truncate text-[11px] capitalize text-slate-500">
              {activeBusiness
                ? `${activeBusiness.role} · ${activeBusiness.currency}`
                : "No active business"}
            </p>
          </div>
        </div>
        <ChevronDown className="h-4 w-4 shrink-0 text-slate-400" />
      </button>

      {open && (
        <>
          <div
            className="fixed inset-0 z-10"
            onClick={() => setOpen(false)}
          />
          <div className="absolute left-0 right-0 z-20 mt-1.5 rounded-2xl border border-[#24123A]/10 bg-white py-1.5 shadow-xl">
            <div className="px-3 py-1.5 text-[11px] font-bold uppercase tracking-wider text-slate-400">
              Workspaces ({businesses.length})
            </div>
            {businesses.map((biz) => {
              const isSelected = biz.id === activeBusinessId;
              return (
                <button
                  key={biz.id}
                  type="button"
                  onClick={() => {
                    setActiveBusinessId(biz.id);
                    setOpen(false);
                  }}
                  className={`flex w-full items-center justify-between px-3 py-2 text-left text-sm transition hover:bg-[#FFFDF7] ${
                    isSelected
                      ? "bg-[#FFF4E0] font-bold text-[#24123A]"
                      : "text-slate-700"
                  }`}
                >
                  <span className="truncate">{biz.name}</span>
                  <span className="ml-2 shrink-0 rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] font-semibold capitalize text-slate-600">
                    {biz.role}
                  </span>
                </button>
              );
            })}
            <div className="my-1 border-t border-slate-100" />
            <button
              type="button"
              onClick={() => {
                setOpen(false);
                navigate("/onboarding");
              }}
              className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm font-bold text-[#1F7A5A] hover:bg-[#FFF4E0]/60"
            >
              <Plus className="h-4 w-4" />
              Create New Business
            </button>
          </div>
        </>
      )}
    </div>
  );
}
