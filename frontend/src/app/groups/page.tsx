"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Plus, Users } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import { formatINR } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

export default function GroupsPage() {
  const router = useRouter();
  const user = useAppStore((s) => s.user);
  const pushToast = useAppStore((s) => s.pushToast);

  const [title, setTitle] = useState("Friday Team Lunch");
  const [joinCode, setJoinCode] = useState("");
  const [creating, setCreating] = useState(false);

  const { data, refetch } = useQuery({
    queryKey: ["groups"],
    queryFn: () => api.listGroups(),
    enabled: Boolean(user),
  });

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    try {
      const grp = await api.createGroup({ title, city: user?.city });
      await refetch();
      router.push(`/groups/${grp.code}`);
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Could not create group", "error");
    } finally {
      setCreating(false);
    }
  };

  const handleJoin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!joinCode.trim()) return;
    try {
      const grp = await api.joinGroup(joinCode.trim());
      router.push(`/groups/${grp.code}`);
    } catch (err) {
      pushToast(err instanceof Error ? err.message : "Invalid invite code", "error");
    }
  };

  return (
    <AppShell showCartPanel={false}>
      <div className="mx-auto max-w-4xl px-4 py-6 sm:px-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-ink">Group Orders</h1>
          <p className="text-sm text-ink-muted">
            Order together safely — every participant&apos;s allergies are enforced on the shared cart.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <form onSubmit={handleCreate} className="card p-5 space-y-3">
            <h2 className="text-sm font-bold text-ink">Start a new group</h2>
            <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Group title" className="input" />
            <button type="submit" disabled={creating} className="btn-primary w-full text-xs">
              <Plus className="h-4 w-4" /> Create Group Order
            </button>
          </form>

          <form onSubmit={handleJoin} className="card p-5 space-y-3">
            <h2 className="text-sm font-bold text-ink">Join with invite code</h2>
            <input value={joinCode} onChange={(e) => setJoinCode(e.target.value)} placeholder="GRP-xxxxxxxxxxxx" className="input font-mono" />
            <button type="submit" className="btn-secondary w-full text-xs">
              Join Group <ArrowRight className="h-4 w-4" />
            </button>
          </form>
        </div>

        <div className="space-y-3">
          <h2 className="text-sm font-bold text-ink">Your groups</h2>
          {!data || data.groups.length === 0 ? (
            <div className="card p-10 text-center text-xs text-ink-muted">
              <Users className="mx-auto mb-2 h-8 w-8 text-ink-muted" />
              No active group orders yet. Create one above and share the code!
            </div>
          ) : (
            data.groups.map((g) => (
              <Link key={g.id} href={`/groups/${g.code}`} className="card flex items-center justify-between p-4 hover:shadow-card">
                <div>
                  <p className="text-sm font-bold text-ink">{g.title}</p>
                  <p className="text-xs text-ink-muted">
                    <span className="font-mono">{g.code}</span> · {g.members.length} participant(s) · {g.city}
                  </p>
                </div>
                <span className="text-sm font-bold text-brand">{formatINR(g.total)}</span>
              </Link>
            ))
          )}
        </div>
      </div>
    </AppShell>
  );
}
