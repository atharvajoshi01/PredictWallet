"use client";

import { useState, useRef, useEffect } from "react";
import { motion, AnimatePresence } from "motion/react";
import { Bot, Send, User, FileText, Loader2, Shield } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:5001";

interface Source {
  text: string;
  relevance_score: number;
}

interface Message {
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  confidence?: number;
}

const QUICK_QUESTIONS = [
  "What's my biggest financial risk?",
  "How can I save $500 this month?",
  "Why is my food spending so high?",
  "Am I on track for next month?",
  "What bills are coming up?",
  "How stable is my income?",
];

export default function AdvisorPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const sendMessage = async (question: string) => {
    if (!question.trim() || loading) return;

    const userMessage: Message = { role: "user", content: question };
    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setLoading(true);
    setError(null);

    try {
      const res = await fetch(`${API_BASE}/api/advisor/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Request failed" }));
        throw new Error(err.detail || `Error: ${res.status}`);
      }

      const data = await res.json();
      const aiMessage: Message = {
        role: "assistant",
        content: data.answer,
        sources: data.sources,
        confidence: data.confidence,
      };
      setMessages((prev) => [...prev, aiMessage]);
    } catch (e) {
      const errMsg = e instanceof Error ? e.message : "Something went wrong";
      setError(errMsg);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Sorry, I encountered an error: ${errMsg}. Make sure you've uploaded financial data and Ollama is running.`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col">
      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        className="mb-4 flex items-center justify-between"
      >
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI Financial Advisor</h1>
          <p className="text-sm text-zinc-500">
            Powered by Llama 3.1 + RAG — grounded in your actual data
          </p>
        </div>
        <Badge variant="outline" className="border-emerald-500/30 text-emerald-400">
          <div className="mr-1.5 h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
          Local & Private
        </Badge>
      </motion.div>

      {/* Chat Area */}
      <Card className="flex-1 overflow-hidden border-zinc-800/50 bg-zinc-900/30 backdrop-blur-xl">
        <CardContent className="flex h-full flex-col p-0">
          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-6 space-y-6">
            {messages.length === 0 && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="flex h-full flex-col items-center justify-center text-center"
              >
                <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-2xl bg-emerald-500/10 border border-emerald-500/20">
                  <Bot className="h-8 w-8 text-emerald-400" />
                </div>
                <h3 className="text-lg font-semibold mb-2">Ask me anything about your finances</h3>
                <p className="text-sm text-zinc-500 max-w-md mb-8">
                  I have full context of your transactions, predictions, and alerts.
                  Every answer is grounded in your actual data.
                </p>
                <div className="grid grid-cols-2 gap-2 max-w-lg">
                  {QUICK_QUESTIONS.map((q, i) => (
                    <motion.button
                      key={q}
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: i * 0.1 }}
                      onClick={() => sendMessage(q)}
                      className="rounded-lg border border-zinc-800/50 bg-zinc-900/50 px-3 py-2 text-left text-xs text-zinc-400 transition-all hover:border-emerald-500/30 hover:bg-emerald-500/5 hover:text-zinc-200"
                    >
                      {q}
                    </motion.button>
                  ))}
                </div>
              </motion.div>
            )}

            <AnimatePresence>
              {messages.map((msg, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.3 }}
                  className={cn("flex gap-3", msg.role === "user" ? "justify-end" : "justify-start")}
                >
                  {msg.role === "assistant" && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-emerald-500/10 border border-emerald-500/20">
                      <Bot className="h-4 w-4 text-emerald-400" />
                    </div>
                  )}

                  <div
                    className={cn(
                      "max-w-[75%] rounded-xl px-4 py-3",
                      msg.role === "user"
                        ? "bg-emerald-500/10 border border-emerald-500/20 text-zinc-100"
                        : "bg-zinc-800/50 border border-zinc-700/30 text-zinc-200"
                    )}
                  >
                    <p className="text-sm whitespace-pre-wrap leading-relaxed">{msg.content}</p>

                    {/* Sources */}
                    {msg.sources && msg.sources.length > 0 && (
                      <div className="mt-3 border-t border-zinc-700/30 pt-3">
                        <p className="text-[10px] uppercase tracking-wider text-zinc-500 mb-2 flex items-center gap-1">
                          <FileText className="h-3 w-3" /> Sources
                        </p>
                        <div className="space-y-1">
                          {msg.sources.map((s, j) => (
                            <div key={j} className="text-[11px] text-zinc-500 flex items-start gap-1.5">
                              <span className="text-emerald-500 mt-0.5">•</span>
                              <span className="line-clamp-2">{s.text}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Confidence */}
                    {msg.confidence !== undefined && msg.confidence > 0 && (
                      <div className="mt-2 flex items-center gap-2">
                        <span className="text-[10px] text-zinc-500">Confidence</span>
                        <Progress value={msg.confidence * 100} className="h-1 w-20" />
                        <span className="text-[10px] text-zinc-500">{Math.round(msg.confidence * 100)}%</span>
                      </div>
                    )}
                  </div>

                  {msg.role === "user" && (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-zinc-800 border border-zinc-700/30">
                      <User className="h-4 w-4 text-zinc-400" />
                    </div>
                  )}
                </motion.div>
              ))}
            </AnimatePresence>

            {/* Typing indicator */}
            {loading && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="flex items-center gap-3"
              >
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/10 border border-emerald-500/20">
                  <Bot className="h-4 w-4 text-emerald-400" />
                </div>
                <div className="rounded-xl bg-zinc-800/50 border border-zinc-700/30 px-4 py-3">
                  <div className="flex items-center gap-1.5">
                    <Loader2 className="h-3 w-3 animate-spin text-emerald-400" />
                    <span className="text-xs text-zinc-500">Analyzing your data...</span>
                  </div>
                </div>
              </motion.div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Input */}
          <div className="border-t border-zinc-800/50 p-4">
            <div className="flex items-center gap-2">
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && sendMessage(input)}
                placeholder="Ask about your finances..."
                disabled={loading}
                className="flex-1 rounded-lg border border-zinc-800/50 bg-zinc-900/50 px-4 py-2.5 text-sm text-zinc-100 placeholder-zinc-600 outline-none transition-colors focus:border-emerald-500/30 focus:ring-1 focus:ring-emerald-500/20 disabled:opacity-50"
              />
              <Button
                onClick={() => sendMessage(input)}
                disabled={!input.trim() || loading}
                size="icon"
                className="h-10 w-10 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 hover:bg-emerald-500/20 disabled:opacity-30"
              >
                <Send className="h-4 w-4" />
              </Button>
            </div>
            <div className="mt-2 flex items-center justify-center gap-1.5">
              <Shield className="h-3 w-3 text-zinc-600" />
              <p className="text-[10px] text-zinc-600">
                100% private — your data never leaves your device
              </p>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
