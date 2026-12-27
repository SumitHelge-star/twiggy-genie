"use client";

import { Copy, LogOut, Moon, Sun, Terminal, Volume2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/AppShell";
import { MCP_URL, api } from "@/lib/api";
import { useAppStore } from "@/store/useAppStore";

export default function SettingsPage() {
  const router = useRouter();
  const { darkMode, toggleDarkMode, voiceTtsEnabled, toggleVoiceTts, clearAuth, pushToast } = useAppStore();

  const copyMcp = () => {
    navigator.clipboard.writeText(MCP_URL);
    pushToast("MCP endpoint copied!", "success");
  };

  const handleLogout = async () => {
    try {
      await api.logout();
    } catch {
      // ignore
    }
    clearAuth();
    router.replace("/login");
  };

  return (
    <AppShell showCartPanel={false}>
      <div className="mx-auto max-w-3xl px-4 py-6 sm:px-6 space-y-6">
        <div>
          <h1 className="text-2xl font-bold text-ink">Settings &amp; MCP Connection</h1>
          <p className="text-sm text-ink-muted">Customize your experience or connect external MCP-compatible AI assistants.</p>
        </div>

        <div className="card divide-y divide-surface-border">
          <div className="flex items-center justify-between p-4">
            <div className="flex items-center gap-3">
              {darkMode ? <Moon className="h-5 w-5 text-brand" /> : <Sun className="h-5 w-5 text-brand" />}
              <div>
                <p className="text-sm font-semibold text-ink">Appearance</p>
                <p className="text-xs text-ink-muted">{darkMode ? "Dark mode enabled" : "Light mode enabled"}</p>
              </div>
            </div>
            <button onClick={toggleDarkMode} className="btn-secondary text-xs">
              Switch to {darkMode ? "Light" : "Dark"}
            </button>
          </div>

          <div className="flex items-center justify-between p-4">
            <div className="flex items-center gap-3">
              <Volume2 className="h-5 w-5 text-brand" />
              <div>
                <p className="text-sm font-semibold text-ink">Spoken AI Replies (TTS)</p>
                <p className="text-xs text-ink-muted">Automatically read Genie responses aloud</p>
              </div>
            </div>
            <button onClick={toggleVoiceTts} className="btn-secondary text-xs">
              {voiceTtsEnabled ? "Enabled" : "Disabled"}
            </button>
          </div>
        </div>

        <div className="card p-5 space-y-3">
          <h2 className="flex items-center gap-2 text-sm font-bold text-ink">
            <Terminal className="h-4 w-4 text-brand" /> Remote MCP Server (Streamable HTTP)
          </h2>
          <p className="text-xs text-ink-secondary">
            Connect Claude Desktop, MCP Inspector, or custom agents using the same 8 verified commerce tools.
          </p>
          <div className="flex items-center gap-2">
            <code className="flex-1 truncate rounded-xl border border-surface-border bg-surface-bg px-3 py-2 font-mono text-xs text-ink">
              {MCP_URL}
            </code>
            <button onClick={copyMcp} className="btn-secondary text-xs">
              <Copy className="h-3.5 w-3.5" /> Copy
            </button>
          </div>
          <p className="text-[11px] text-ink-muted">
            Header: <code>Authorization: Bearer &lt;token&gt;</code> · Mint an isolated eval token via <code>POST /api/eval/token</code>
          </p>
        </div>

        <button onClick={handleLogout} className="btn-secondary text-red-600 hover:bg-red-50">
          <LogOut className="h-4 w-4" /> Sign out
        </button>
      </div>
    </AppShell>
  );
}
