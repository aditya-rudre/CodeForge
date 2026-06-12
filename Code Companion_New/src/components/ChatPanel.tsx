import { useChat } from "@ai-sdk/react";
import { DefaultChatTransport, type UIMessage } from "ai";
import { useEffect, useMemo, useRef, useState } from "react";
import { Send, Sparkles, User } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { MarkdownView } from "./MarkdownView";

interface ChatPanelProps {
  code: string;
  docs: string;
}

const SUGGESTIONS = [
  "Explain what this code does",
  "List all classes and their responsibilities",
  "What are the external dependencies?",
  "Write an example usage",
];

export function ChatPanel({ code, docs }: ChatPanelProps) {
  const [input, setInput] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);

  const transport = useMemo(
    () =>
      new DefaultChatTransport({
        api: "/api/chat",
        body: () => ({ code, docs }),
      }),
    [code, docs],
  );

  const { messages, sendMessage, status } = useChat({
    transport,
  });

  const isLoading = status === "submitted" || status === "streaming";

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const handleSend = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || isLoading) return;
    setInput("");
    if (!code.trim()) {
      alert("Paste some Python code first.");
      return;
    }
    await sendMessage({ text: trimmed });
  };

  return (
    <div className="flex h-full flex-col">
      <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 ? (
          <div className="space-y-3">
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Sparkles className="size-4 text-primary" />
              Ask anything about your code
            </div>
            <div className="grid gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => handleSend(s)}
                  className="text-left text-sm rounded-md border border-border bg-card/50 hover:bg-card px-3 py-2 transition"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((m: UIMessage) => {
            const text = m.parts
              .map((p) => (p.type === "text" ? p.text : ""))
              .join("");
            const isUser = m.role === "user";
            return (
              <div key={m.id} className="flex gap-3">
                <div
                  className={`size-7 shrink-0 rounded-full flex items-center justify-center ${
                    isUser ? "bg-secondary" : "bg-primary text-primary-foreground"
                  }`}
                >
                  {isUser ? <User className="size-4" /> : <Sparkles className="size-4" />}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="text-xs text-muted-foreground mb-1">
                    {isUser ? "You" : "Assistant"}
                  </div>
                  {isUser ? (
                    <div className="text-sm whitespace-pre-wrap">{text}</div>
                  ) : (
                    <MarkdownView content={text || "..."} />
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

      <div className="border-t border-border p-3">
        <div className="flex gap-2">
          <Textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSend(input);
              }
            }}
            placeholder="Ask about the code... (Shift+Enter for newline)"
            className="min-h-[60px] resize-none bg-input/40"
            disabled={isLoading}
          />
          <Button
            onClick={() => handleSend(input)}
            disabled={isLoading || !input.trim()}
            size="icon"
            className="self-end h-10 w-10"
          >
            <Send className="size-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}
