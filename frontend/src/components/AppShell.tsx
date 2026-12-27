"use client";

import { AnimatePresence, motion } from "framer-motion";
import {
  Compass,
  Heart,
  Menu,
  MessageSquarePlus,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Receipt,
  Settings,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Sun,
  User as UserIcon,
  Users,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { cn, formatINR } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";
import { TwiggyLogo } from "./Logo";
import { SmartCart } from "./SmartCart";

const NAV_ITEMS = [
  { href: "/", label: "Genie Chat", icon: Sparkles },
  { href: "/discover", label: "Discover", icon: Compass },
  { href: "/orders", label: "My Orders", icon: Receipt },
  { href: "/favourites", label: "Favourites", icon: Heart },
  { href: "/groups", label: "Group Orders", icon: Users },
  { href: "/preferences", label: "Diet & Safety", icon: ShieldCheck },
];

export function AppShell({
  children,
  showCartPanel = true,
}: {
  children: React.ReactNode;
  showCartPanel?: boolean;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    user,
    authChecked,
    cart,
    conversations,
    activeConversationId,
    setActiveConversationId,
    sidebarOpen,
    toggleSidebar,
    mobileSidebarOpen,
    setMobileSidebarOpen,
    mobileCartOpen,
    setMobileCartOpen,
    darkMode,
    toggleDarkMode,
  } = useAppStore();

  useEffect(() => {
    if (authChecked && !user) {
      router.replace("/login");
    }
  }, [authChecked, user, router]);

  if (!authChecked || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-surface-bg">
        <div className="flex flex-col items-center gap-3">
          <TwiggyLogo />
          <div className="h-1.5 w-32 overflow-hidden rounded-full bg-surface-muted">
            <div className="h-full w-1/2 animate-pulse rounded-full bg-brand" />
          </div>
        </div>
      </div>
    );
  }

  const handleNewChat = () => {
    setActiveConversationId(null);
    setMobileSidebarOpen(false);
    router.push("/");
  };

  const renderSidebarContent = (compact: boolean) => (
    <div className="flex h-full flex-col justify-between bg-surface-card border-r border-surface-border">
      <div className="flex flex-col overflow-hidden">
        <div className="flex items-center justify-between px-3.5 py-3.5">
          <Link href="/" onClick={() => setMobileSidebarOpen(false)}>
            <TwiggyLogo compact={compact} />
          </Link>
          <button
            onClick={toggleSidebar}
            className="hidden rounded-lg p-1.5 text-ink-muted hover:bg-surface-muted hover:text-ink lg:flex"
            aria-label="Toggle sidebar"
          >
            {compact ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
          </button>
          <button
            onClick={() => setMobileSidebarOpen(false)}
            className="rounded-lg p-1.5 text-ink-muted hover:bg-surface-muted lg:hidden"
            aria-label="Close menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="px-3 pb-2">
          <button onClick={handleNewChat} className={cn("btn-primary w-full", compact && "px-2")}>
            <MessageSquarePlus className="h-4 w-4" />
            {!compact && <span>New chat</span>}
          </button>
        </div>

        <nav className="mt-1 space-y-0.5 px-2.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileSidebarOpen(false)}
                className={cn(
                  "flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium transition-colors",
                  active
                    ? "bg-brand-soft text-brand dark:bg-brand/15"
                    : "text-ink-secondary hover:bg-surface-muted hover:text-ink",
                  compact && "justify-center px-2"
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {!compact && <span className="truncate">{item.label}</span>}
              </Link>
            );
          })}
        </nav>

        {!compact && conversations.length > 0 && (
          <div className="mt-5 flex-1 overflow-y-auto px-3">
            <p className="mb-1.5 px-2 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
              Recent chats
            </p>
            <div className="space-y-0.5">
              {conversations.slice(0, 8).map((c) => (
                <button
                  key={c.id}
                  onClick={() => {
                    setActiveConversationId(c.id);
                    setMobileSidebarOpen(false);
                    router.push("/");
                  }}
                  className={cn(
                    "w-full truncate rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors",
                    activeConversationId === c.id && pathname === "/"
                      ? "bg-surface-muted font-semibold text-ink"
                      : "text-ink-secondary hover:bg-surface-muted"
                  )}
                >
                  {c.title}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="border-t border-surface-border p-2.5 space-y-1">
        <button
          onClick={toggleDarkMode}
          className={cn(
            "flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium text-ink-secondary hover:bg-surface-muted",
            compact && "justify-center px-2"
          )}
        >
          {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          {!compact && <span>{darkMode ? "Light mode" : "Dark mode"}</span>}
        </button>
        <Link
          href="/settings"
          onClick={() => setMobileSidebarOpen(false)}
          className={cn(
            "flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium text-ink-secondary hover:bg-surface-muted",
            pathname === "/settings" && "bg-surface-muted text-ink",
            compact && "justify-center px-2"
          )}
        >
          <Settings className="h-4 w-4" />
          {!compact && <span>Settings</span>}
        </Link>
        <Link
          href="/profile"
          onClick={() => setMobileSidebarOpen(false)}
          className={cn(
            "flex items-center gap-2.5 rounded-xl px-2.5 py-2 transition-colors hover:bg-surface-muted",
            compact && "justify-center"
          )}
        >
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand text-xs font-bold text-white">
            {user.name.slice(0, 1).toUpperCase()}
          </div>
          {!compact && (
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-semibold text-ink">{user.name}</p>
              <p className="truncate text-[11px] text-ink-muted">
                {user.city} · {user.diet}
              </p>
            </div>
          )}
        </Link>
      </div>
    </div>
  );

  return (
    <div className="flex h-screen w-full overflow-hidden bg-surface-bg">
      {/* Desktop Left Sidebar */}
      <aside className={cn("hidden shrink-0 transition-all duration-200 lg:block", sidebarOpen ? "w-60" : "w-[72px]")}>
        {renderSidebarContent(!sidebarOpen)}
      </aside>

      {/* Mobile Sidebar Drawer */}
      <AnimatePresence>
        {mobileSidebarOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileSidebarOpen(false)}
              className="fixed inset-0 z-40 bg-black/40 lg:hidden"
            />
            <motion.aside
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ type: "spring", damping: 28, stiffness: 320 }}
              className="fixed inset-y-0 left-0 z-50 w-64 lg:hidden"
            >
              {renderSidebarContent(false)}
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Mobile Top Bar */}
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-surface-border bg-surface-card px-3 lg:hidden">
          <button
            onClick={() => setMobileSidebarOpen(true)}
            className="rounded-lg p-2 text-ink hover:bg-surface-muted"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <TwiggyLogo />
          <Link href="/profile" className="flex h-8 w-8 items-center justify-center rounded-full bg-brand text-xs font-bold text-white">
            {user.name.slice(0, 1).toUpperCase()}
          </Link>
        </header>

        <main className="min-h-0 flex-1 overflow-y-auto pb-16 lg:pb-0">{children}</main>

        {/* Mobile Bottom Nav */}
        <nav className="fixed inset-x-0 bottom-0 z-30 flex h-14 items-center justify-around border-t border-surface-border bg-surface-card lg:hidden">
          {[
            { href: "/", label: "Chat", icon: Sparkles },
            { href: "/discover", label: "Explore", icon: Compass },
            { href: "/orders", label: "Orders", icon: Receipt },
            { href: "/profile", label: "Profile", icon: UserIcon },
          ].map((it) => {
            const Icon = it.icon;
            const active = it.href === "/" ? pathname === "/" : pathname.startsWith(it.href);
            return (
              <Link
                key={it.href}
                href={it.href}
                className={cn(
                  "flex flex-col items-center gap-0.5 px-3 py-1 text-[10px] font-medium",
                  active ? "text-brand" : "text-ink-muted"
                )}
              >
                <Icon className="h-5 w-5" />
                <span>{it.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      {/* Desktop Right Smart Cart Panel */}
      {showCartPanel && (
        <aside className="hidden w-80 shrink-0 border-l border-surface-border xl:block">
          <SmartCart />
        </aside>
      )}

      {/* Floating Cart Button (tablet & mobile) */}
      {showCartPanel && cart && cart.item_count > 0 && (
        <button
          onClick={() => setMobileCartOpen(true)}
          className="fixed bottom-16 right-4 z-30 flex items-center gap-2 rounded-full bg-brand px-4 py-2.5 text-sm font-semibold text-white shadow-float xl:hidden"
        >
          <ShoppingBag className="h-4 w-4" />
          <span>{cart.item_count} · {formatINR(cart.total)}</span>
        </button>
      )}

      {/* Mobile Bottom-Sheet Cart */}
      <AnimatePresence>
        {mobileCartOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileCartOpen(false)}
              className="fixed inset-0 z-40 bg-black/40 xl:hidden"
            />
            <motion.div
              initial={{ y: "100%" }}
              animate={{ y: 0 }}
              exit={{ y: "100%" }}
              transition={{ type: "spring", damping: 28, stiffness: 300 }}
              className="fixed inset-x-0 bottom-0 z-50 h-[82vh] overflow-hidden rounded-t-3xl border-t border-surface-border bg-surface-card xl:hidden"
            >
              <SmartCart onNavigate={() => setMobileCartOpen(false)} />
            </motion.div>
          </>
        )}
      </AnimatePresence>
    </div>
  );
}
