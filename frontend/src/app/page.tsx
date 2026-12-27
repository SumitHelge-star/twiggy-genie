"use client";

import { motion } from "framer-motion";
import { ArrowUp, Loader2, ShieldCheck, Sparkles, Square } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { DishCard } from "@/components/DishCard";
import { OrderPreviewCard } from "@/components/chat/OrderPreviewCard";
import { ToolTraceList } from "@/components/chat/ToolTraceList";
import { speakText, VoiceControls } from "@/components/chat/VoiceControls";
import { api, streamChat } from "@/lib/api";
import type { ChatMessage, Dish, Order, OrderPreview, ToolTrace } from "@/lib/types";
import { cn, formatINR } from "@/lib/utils";
import { useAppStore } from "@/store/useAppStore";

const SUGGESTION_CHIPS = [
  "Spicy food under ₹300",
  "Jain-friendly meals",
  "Something in 20 minutes",
  "Healthy vegetarian dinner",
  "Order my usual",
  "Mujhe 300 ke andar kuch spicy khana hai",
];

function renderSimpleMarkdown(text: string) {
  // Safe lightweight markdown renderer (**bold**, `code`, line breaks)
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*|\n)/g);
  return parts.map((part, idx) => {
    if (part === "\n") return <br key={idx} />;
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={idx} className="font-semibold text-ink">{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code key={idx} className="rounded bg-surface-muted px-1.5 py-0.5 font-mono text-[12px] text-brand">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("*") && part.endsWith("*")) {
      return <em key={idx}>{part.slice(1, -1)}</em>;
    }
    return <span key={idx}>{part}</span>;
  });
}

export default function ChatPage() {
  const user = useAppStore((s) => s.user);
  const activeConversationId = useAppStore((s) => s.activeConversationId);
  const setActiveConversationId = useAppStore((s) => s.setActiveConversationId);
  const refreshCart = useAppStore((s) => s.refreshCart);
  const refreshConversations = useAppStore((s) => s.refreshConversations);
  const voiceTtsEnabled = useAppStore((s) => s.voiceTtsEnabled);

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [statusNote, setStatusNote] = useState<string | null>(null);
  const [contextual, setContextual] = useState<{ greeting: string; subtitle: string; city: string; dishes: Dish[] } | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);
  const skipFetchConvIdRef = useRef<string | null>(null);

  useEffect(() => {
    if (!user) return;
    api.contextualRecommendations().then(setContextual).catch(() => {});
  }, [user]);

  useEffect(() => {
    if (!activeConversationId) {
      setMessages([]);
      return;
    }
    if (skipFetchConvIdRef.current === activeConversationId) {
      skipFetchConvIdRef.current = null;
      return;
    }
    api
      .getConversation(activeConversationId)
      .then((conv) => setMessages(conv.messages || []))
      .catch(() => setMessages([]));
  }, [activeConversationId]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streaming]);

  const sendMessage = useCallback(
    async (rawText?: string) => {
      const text = (rawText ?? input).trim();
      if (!text || streaming) return;
      setInput("");

      const userMsg: ChatMessage = {
        id: `u-${Date.now()}`,
        role: "user",
        content: text,
      };
      const assistantId = `a-${Date.now()}`;
      const placeholder: ChatMessage = {
        id: assistantId,
        role: "assistant",
        content: "",
        metadata: { tool_traces: [], dish_cards: [], order_preview: null, order_result: null },
      };

      setMessages((prev) => [...prev, userMsg, placeholder]);
      setStreaming(true);
      setStatusNote("Thinking...");

      const ctrl = new AbortController();
      abortRef.current = ctrl;
      let fullReply = "";
      let traces: ToolTrace[] = [];
      let dishCards: Dish[] = [];
      let preview: OrderPreview | null = null;
      let orderResult: Order | null = null;

      try {
        await streamChat(text, activeConversationId, {
          signal: ctrl.signal,
          onConversation: ({ conversation_id }) => {
            if (conversation_id !== activeConversationId) {
              skipFetchConvIdRef.current = conversation_id;
              setActiveConversationId(conversation_id);
            }
          },
          onStatus: ({ text: st }) => setStatusNote(st),
          onToolTrace: (trace) => {
            traces = [...traces, trace];
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, metadata: { ...m.metadata, tool_traces: traces } } : m))
            );
          },
          onDishCards: (dishes) => {
            dishCards = dishes;
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, metadata: { ...m.metadata, dish_cards: dishCards } } : m))
            );
          },
          onOrderPreview: (pv) => {
            preview = pv;
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, metadata: { ...m.metadata, order_preview: preview } } : m))
            );
          },
          onOrderResult: (ord) => {
            orderResult = ord;
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, metadata: { ...m.metadata, order_result: orderResult } } : m))
            );
          },
          onDelta: (piece) => {
            setStatusNote(null);
            fullReply += piece;
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, content: fullReply } : m))
            );
          },
          onDone: async ({ engine }) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? { ...m, metadata: { ...m.metadata, engine, tool_traces: traces, dish_cards: dishCards, order_preview: preview, order_result: orderResult } }
                  : m
              )
            );
            if (voiceTtsEnabled && fullReply) speakText(fullReply);
            await Promise.all([refreshCart(), refreshConversations()]);
          },
          onError: (msg) => {
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, content: msg } : m))
            );
          },
        });
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, content: "Something went wrong reaching Twiggy Genie." } : m
            )
          );
        }
      } finally {
        setStreaming(false);
        setStatusNote(null);
        abortRef.current = null;
      }
    },
    [activeConversationId, input, refreshCart, refreshConversations, setActiveConversationId, streaming, voiceTtsEnabled]
  );

  const stopStream = () => {
    abortRef.current?.abort();
    setStreaming(false);
    setStatusNote(null);
  };

  const firstName = user?.name?.split(" ")[0] || "there";
  const greeting = contextual?.greeting || "Good evening";

  return (
    <AppShell>
      <div className="flex h-full flex-col">
        {/* Top Safety Bar */}
        <div className="flex shrink-0 items-center justify-between border-b border-surface-border bg-surface-card/80 px-4 py-2.5 backdrop-blur">
          <div className="flex items-center gap-2 text-xs text-ink-secondary">
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 font-semibold text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300">
              <ShieldCheck className="h-3.5 w-3.5" />
              {user?.diet}
            </span>
            {user?.allergens && user.allergens.length > 0 && (
              <span className="rounded-full bg-red-50 px-2.5 py-0.5 font-medium text-red-700 dark:bg-red-950/40 dark:text-red-300">
                No {user.allergens.join(", ")}
              </span>
            )}
            <span className="hidden text-ink-muted sm:inline">· {user?.city}</span>
          </div>
          <Link href="/preferences" className="text-xs font-medium text-brand hover:underline">
            Edit safety rules
          </Link>
        </div>

        {/* Message Stream */}
        <div className="flex-1 overflow-y-auto px-4 py-6">
          <div className="mx-auto max-w-3xl">
            {messages.length === 0 ? (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex flex-col items-center pt-4 text-center md:pt-8"
              >
                <div className="mb-4 inline-flex items-center gap-1.5 rounded-full border border-brand-border bg-brand-soft px-3.5 py-1 text-xs font-semibold text-brand">
                  <Sparkles className="h-3.5 w-3.5" />
                  AI Ordering · English &amp; Hinglish
                </div>
                <h1 className="text-3xl font-bold tracking-tight text-ink sm:text-4xl">
                  {greeting}, {firstName}
                </h1>
                <p className="mt-2 text-base text-ink-secondary">What are you craving today?</p>

                <div className="mt-6 flex flex-wrap justify-center gap-2">
                  {SUGGESTION_CHIPS.map((chip) => (
                    <button
                      key={chip}
                      onClick={() => sendMessage(chip)}
                      className="rounded-full border border-surface-border bg-surface-card px-4 py-2 text-xs font-medium text-ink transition-all hover:-translate-y-0.5 hover:border-brand hover:text-brand shadow-soft"
                    >
                      {chip}
                    </button>
                  ))}
                </div>

                {contextual && contextual.dishes.length > 0 && (
                  <div className="mt-10 w-full text-left">
                    <div className="mb-3 flex items-center justify-between">
                      <div>
                        <h3 className="text-sm font-bold text-ink">{contextual.subtitle}</h3>
                        <p className="text-xs text-ink-muted">
                          Safe picks for your {user?.diet} profile in {contextual.city} · illustrative photos
                        </p>
                      </div>
                      <Link href="/discover" className="text-xs font-semibold text-brand hover:underline">
                        View all
                      </Link>
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">
                      {contextual.dishes.slice(0, 3).map((dish) => (
                        <DishCard key={dish.dish_id} dish={dish} compact />
                      ))}
                    </div>
                  </div>
                )}
              </motion.div>
            ) : (
              <div className="space-y-5">
                {messages.map((msg) => {
                  const isUser = msg.role === "user";
                  return (
                    <div key={msg.id} className={cn("flex", isUser ? "justify-end" : "justify-start")}>
                      <div className={cn("max-w-[92%] sm:max-w-[85%]", isUser && "flex justify-end")}>
                        {isUser ? (
                          <div className="rounded-2xl rounded-br-md bg-brand px-4 py-2.5 text-sm font-medium text-white shadow-soft">
                            {msg.content}
                          </div>
                        ) : (
                          <div className="w-full space-y-2">
                            <ToolTraceList traces={msg.metadata?.tool_traces} />
                            <div className="card p-4 text-sm leading-relaxed text-ink-secondary">
                              {msg.content ? (
                                renderSimpleMarkdown(msg.content)
                              ) : (
                                <span className="inline-flex items-center gap-2 text-xs text-ink-muted">
                                  <Loader2 className="h-3.5 w-3.5 animate-spin text-brand" />
                                  {statusNote || "Cooking up safe options..."}
                                </span>
                              )}

                              {msg.metadata?.order_preview && (
                                <OrderPreviewCard preview={msg.metadata.order_preview} />
                              )}

                              {msg.metadata?.order_result && (
                                <div className="mt-3 flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs dark:border-emerald-900 dark:bg-emerald-950/30">
                                  <div>
                                    <p className="font-bold text-emerald-800 dark:text-emerald-200">
                                      Order {msg.metadata.order_result.order_id} · {msg.metadata.order_result.status}
                                    </p>
                                    <p className="text-emerald-700/80 dark:text-emerald-300/80">
                                      {msg.metadata.order_result.restaurant_name} · {formatINR(msg.metadata.order_result.total)}
                                    </p>
                                  </div>
                                  <Link
                                    href={`/orders/${msg.metadata.order_result.order_id}`}
                                    className="rounded-lg bg-emerald-600 px-3 py-1.5 font-semibold text-white hover:bg-emerald-700"
                                  >
                                    Track
                                  </Link>
                                </div>
                              )}
                            </div>

                            {msg.metadata?.dish_cards && msg.metadata.dish_cards.length > 0 && (
                              <div className="grid gap-3 pt-1 sm:grid-cols-2 lg:grid-cols-3">
                                {msg.metadata.dish_cards.map((dish) => (
                                  <DishCard key={dish.dish_id} dish={dish} compact />
                                ))}
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
                <div ref={endRef} />
              </div>
            )}
          </div>
        </div>

        {/* Composer */}
        <div className="shrink-0 border-t border-surface-border bg-surface-card px-4 py-3">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage();
            }}
            className="mx-auto flex max-w-3xl items-center gap-2 rounded-2xl border border-surface-border bg-surface-bg px-3 py-2 focus-within:border-brand focus-within:ring-2 focus-within:ring-brand/15"
          >
            <VoiceControls
              onTranscript={(t) => {
                setInput(t);
              }}
            />
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder='Ask Genie: "Spicy veg under ₹300 in 30 min" or "300 ke andar biryani"'
              className="flex-1 bg-transparent text-sm text-ink placeholder:text-ink-muted focus:outline-none"
            />
            {streaming ? (
              <button
                type="button"
                onClick={stopStream}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-ink text-white"
                aria-label="Stop response"
              >
                <Square className="h-3.5 w-3.5 fill-current" />
              </button>
            ) : (
              <button
                type="submit"
                disabled={!input.trim()}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand text-white transition-all hover:bg-brand-hover disabled:opacity-40"
                aria-label="Send message"
              >
                <ArrowUp className="h-4 w-4" />
              </button>
            )}
          </form>
        </div>
      </div>
    </AppShell>
  );
}
