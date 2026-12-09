"use client";

import { useEffect, useRef, useState } from "react";

const SUGGESTIONS = [
  "List all employees",
  "How many leave days does E001 have?",
  "Show leave history for E001",
];

export default function Home() {
  const [messages, setMessages] = useState([
    {
      role: "agent",
      text: "Hi! I'm the Leave Manager. Ask me about leave balances, employees, or leave history.",
    },
  ]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const sessionIdRef = useRef(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    if (!sessionIdRef.current) {
      sessionIdRef.current = crypto.randomUUID();
    }
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  async function send(text) {
    const content = (text ?? input).trim();
    if (!content || sending) return;

    setInput("");
    setError("");
    setMessages((prev) => [...prev, { role: "user", text: content }]);
    setSending(true);

    try {
      const res = await fetch("/api/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: content, sessionId: sessionIdRef.current }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.error || `Request failed (${res.status})`);
      }
      setMessages((prev) => [...prev, { role: "agent", text: data.reply }]);
    } catch (err) {
      const msg = err?.message || "Something went wrong.";
      setError(msg);
      setMessages((prev) => [...prev, { role: "error", text: msg }]);
    } finally {
      setSending(false);
    }
  }

  function onKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send();
    }
  }

  return (
    <main className="chat">
      <header className="chat__header">
        <div className="chat__logo">LM</div>
        <div>
          <h1 className="chat__title">Leave Manager</h1>
          <p className="chat__subtitle">Gemini + MCP agent &middot; TiDB leave data</p>
        </div>
      </header>

      <div className="chat__body">
        {messages.map((m, i) => (
          <div key={i} className={`msg msg--${m.role === "user" ? "user" : m.role === "error" ? "error" : "agent"}`}>
            {m.text}
          </div>
        ))}
        {sending && (
          <div className="typing" aria-label="Agent is typing">
            <span />
            <span />
            <span />
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {error && <div className="chat__banner">{error}</div>}

      <div className="suggestions">
        {SUGGESTIONS.map((s) => (
          <button key={s} className="chip" disabled={sending} onClick={() => send(s)}>
            {s}
          </button>
        ))}
      </div>

      <footer className="chat__footer">
        <textarea
          className="chat__input"
          rows={1}
          placeholder="Ask about leave balances, e.g. “How many leave days does E001 have?”"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          disabled={sending}
        />
        <button className="chat__send" onClick={() => send()} disabled={sending || !input.trim()}>
          {sending ? "…" : "Send"}
        </button>
      </footer>
    </main>
  );
}
