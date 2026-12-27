"use client";

import { MapPin, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];

export default function ProfilePage() {
  const user = useAppStore((s) => s.user);
  const setUser = useAppStore((s) => s.setUser);
  const pushToast = useAppStore((s) => s.pushToast);

  const [name, setName] = useState(user?.name || "");
  const [city, setCity] = useState(user?.city || "Bengaluru");
  const [saving, setSaving] = useState(false);

  const [label, setLabel] = useState("Office");
  const [line1, setLine1] = useState("");
  const [addrCity, setAddrCity] = useState(user?.city || "Bengaluru");

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await api.updateProfile({ name, city });
      setUser(updated);
      pushToast("Profile updated", "success");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Failed to update", "error");
    } finally {
      setSaving(false);
    }
  };

  const addAddress = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.addAddress({ label, line1, city: addrCity, is_default: true });
      const fresh = await api.me();
      setUser(fresh);
      setLine1("");
      pushToast("Address added & set as default", "success");
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Could not add address", "error");
    }
  };

  const removeAddress = async (id: string) => {
    try {
      await api.deleteAddress(id);
      const fresh = await api.me();
      setUser(fresh);
      pushToast("Address removed", "info");
    } catch {
      pushToast("Could not remove address", "error");
    }
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl px-4 py-6 sm:px-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-ink">Profile &amp; Addresses</h1>
          <p className="text-sm text-ink-muted">Delivery ETA and distance are calculated from your default address.</p>
        </div>

        <form onSubmit={saveProfile} className="card p-5 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink-secondary">Full Name</label>
              <input value={name} onChange={(e) => setName(e.target.value)} className="input" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-ink-secondary">Default City</label>
              <select value={city} onChange={(e) => setCity(e.target.value)} className="input">
                {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
          </div>
          <p className="text-xs text-ink-muted">Email: <span className="font-medium text-ink">{user?.email}</span></p>
          <button type="submit" disabled={saving} className="btn-primary text-xs">
            {saving ? "Saving..." : "Save Profile"}
          </button>
        </form>

        <div className="card p-5 space-y-4">
          <h2 className="text-sm font-bold text-ink">Saved Addresses</h2>
          <div className="space-y-2.5">
            {user?.addresses?.map((a) => (
              <div key={a.id} className="flex items-center justify-between gap-3 rounded-xl border border-surface-border bg-surface-bg p-3">
                <div className="flex items-start gap-2.5">
                  <MapPin className="mt-0.5 h-4 w-4 text-brand shrink-0" />
                  <div>
                    <p className="text-xs font-bold text-ink">
                      {a.label} {a.is_default && <span className="ml-1 rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] text-emerald-700">Default</span>}
                    </p>
                    <p className="text-xs text-ink-secondary">{a.line1} · {a.city}</p>
                  </div>
                </div>
                <button onClick={() => removeAddress(a.id)} className="p-1.5 text-ink-muted hover:text-red-600" aria-label="Delete address">
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            ))}
          </div>

          <form onSubmit={addAddress} className="border-t border-surface-border pt-4 grid gap-2.5 sm:grid-cols-4">
            <input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="Label" className="input" />
            <input required value={line1} onChange={(e) => setLine1(e.target.value)} placeholder="Street / Area" className="input sm:col-span-2" />
            <select value={addrCity} onChange={(e) => setAddrCity(e.target.value)} className="input">
              {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <button type="submit" className="btn-secondary sm:col-span-4 text-xs">
              <Plus className="h-4 w-4" /> Add Delivery Address
            </button>
          </form>
        </div>
      </div>
    </AppShell>
  );
}
