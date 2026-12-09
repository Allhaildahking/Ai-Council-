"use client";

import { useEffect, useRef, useState } from "react";\nimport type { ReactNode } from "react";

function renderInline(text: string): ReactNode[] {
  const pattern = /(\\*\\*[^*]+\\*\\*|__[^_]+__|\\*[^*\\n]+\\*|_[^_\\n]+_|\x60[^\x60]+\x60)/g;
  return text.split(pattern).filter(Boolean).map((part, index) => {
    if ((part.startsWith("**") && part.endsWith("**")) || (part.startsWith("__") && part.endsWith("__"))) {
      return <strong key={index}>{part.slice(2, -2)}</strong>;
    }
    if ((part.startsWith("*") && part.endsWith("*")) || (part.startsWith("_") && part.endsWith("_"))) {
      return <em key={index}>{part.slice(1, -1)}</em>;
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return <code key={index}>{part.slice(1, -1)}</code>;
    }
    return part;
  });
}

function renderMarkdown(source: string): ReactNode {
  const lines = source.replace(/\\r\\n?/g, "\\n").split("\\n");
  const blocks: ReactNode[] = [];
  let paragraph: string[] = [];
  let listItems: string[] = [];
  let listKind: "ul" | "ol" | null = null;

  const flushParagraph = () => {
    if (paragraph.length) {
      blocks.push(<p key={`p-${blocks.length}`}>{renderInline(paragraph.join(" "))}</p>);
      paragraph = [];
    }
  };
  const flushList = () => {
    if (listItems.length && listKind) {
      const List = listKind;
      blocks.push(<List key={`list-${blocks.length}`}>{listItems.map((item, index) => <li key={index}>{renderInline(item)}</li>)}</List>);
    }
    listItems = [];
    listKind = null;
  };

  lines.forEach((line) => {
    const trimmed = line.trim();
    const unordered = trimmed.match(/^[-*+]\\s+(.+)$/);
    const ordered = trimmed.match(/^\\d+[.)]\\s+(.+)$/);
    if (!trimmed) { flushParagraph(); flushList(); return; }
    if (/^(---+|\\*\\*\\*+|___+)$/.test(trimmed)) {
      flushParagraph(); flushList(); blocks.push(<hr key={`hr-${blocks.length}`} />); return;
    }
    const heading = trimmed.match(/^(#{1,4})\\s+(.+)$/);
    if (heading) {
      flushParagraph(); flushList();
      const level = heading[1].length;
      const content = renderInline(heading[2]);
      if (level === 1) blocks.push(<h3 key={blocks.length}>{content}</h3>);
      else if (level === 2) blocks.push(<h4 key={blocks.length}>{content}</h4>);
      else blocks.push(<h5 key={blocks.length}>{content}</h5>);
      return;
    }
    if (unordered || ordered) {
      flushParagraph();
      const kind = unordered ? "ul" : "ol";
      if (listKind && listKind !== kind) flushList();
      listKind = kind;
      listItems.push((unordered || ordered)![1]);
      return;
    }
    flushList();
    paragraph.push(trimmed);
  });
  flushParagraph();
  flushList();
  return <>{blocks}</>;
}

type CouncilMessage = { type: string; model_name?: string; model_id?: string; content?: string; error?: string; round?: number; models?: string[] };
type Provider = { id: string; name: string; model: string };
const API = "";

export default function Home() {
  const [prompt, setPrompt] = useState("");
  const [mode, setMode] = useState("roundtable");
  const [rounds, setRounds] = useState(1);
  const [messages, setMessages] = useState<CouncilMessage[]>([]);
  const [providers, setProviders] = useState<Provider[]>([]);
  const [apiReady, setApiReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    let active = true;
    fetch(`/api/v1/capabilities`)
      .then(async (r) => { if (!r.ok) throw new Error("API unavailable"); return r.json(); })
      .then((data) => { if (active) { setProviders(data.providers || []); setApiReady(true); } })
      .catch(() => { if (active) { setProviders([]); setApiReady(false); } });
    return () => { active = false; abortRef.current?.abort(); };
  }, []);

  async function startCouncil() {
    if (!prompt.trim() || busy) return;
    const controller = new AbortController();
    abortRef.current = controller;
    setBusy(true); setError(""); setMessages([]);
    try {
      const response = await fetch(`/api/v1/council`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt: prompt.trim(), mode, rounds, max_tokens_per_model: 1000 }),
        signal: controller.signal,
      });
      if (!response.ok) {
        let detail = `Council API returned ${response.status}`;
        try { const body = await response.json(); detail = body.detail || detail; } catch {}
        throw new Error(detail);
      }
      if (!response.body) throw new Error("The server did not open a response stream.");
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split("\n\n");
        buffer = frames.pop() || "";
        for (const frame of frames) {
          const line = frame.split("\n").find((part) => part.startsWith("data: "));
          if (!line) continue;
          const event = JSON.parse(line.slice(6)) as CouncilMessage;
          setMessages((current) => [...current, event]);
        }
      }
    } catch (e) {
      if (e instanceof Error && e.name === "AbortError") {
        setMessages((current) => [...current, { type: "session_stopped" }]);
      } else setError(e instanceof Error ? e.message : "Unable to reach the Council API.");
    } finally { setBusy(false); abortRef.current = null; }
  }

  function stopCouncil() { abortRef.current?.abort(); }

  return <main className="shell">
    <header className="topbar">
      <div><div className="eyebrow">MULTI-MODEL INTELLIGENCE</div><h1>AI Council</h1></div>
      <span className={apiReady ? "status online" : "status"}>{apiReady ? "API CONNECTED" : "API OFFLINE"}</span>
    </header>
    <section className="workspace">
      <aside className="panel sidebar">
        <h2>Council members <span className="count">{providers.length}</span></h2>
        {providers.length ? providers.map((p) => <div className="provider" key={p.id}><span className="dot"/><div><strong>{p.name}</strong><small>{p.model}</small></div></div>) : <p className="muted">No live models connected. Configure providers on the API server to populate this list.</p>}
        <div className="rule"><b>01</b><span>Independent first response</span></div>
        <div className="rule"><b>02</b><span>Challenge with reasons, not noise</span></div>
        <div className="rule"><b>03</b><span>Keep disagreement visible</span></div>
        <div className="note">Each model receives the question and the shared discussion transcript. No demo replies or fabricated model identities.</div>
      </aside>
      <section className="panel room">
        <div className="roomhead"><div className="eyebrow">NEW SESSION</div><h2>Put an idea before the council.</h2><p>Models take turns, read earlier contributions, and challenge or build on them.</p></div>
        <div className="feed">
          {messages.length === 0 && <div className="empty"><div className="symbol">◎</div><h3>{busy ? "Calling the council…" : "The room is open."}</h3><p>{busy ? "Waiting for the first provider response." : "Your discussion will appear here, one real model response at a time."}</p></div>}
          {messages.map((m, i) => m.type === "message" ? <article className="message" key={i}><div className="messagemeta"><strong>{m.model_name}</strong><span>ROUND {m.round}</span></div><div className="markdown">{renderMarkdown(m.content || "")}</div></article> : m.type === "synthesis" ? <article className="message synthesis" key={i}><div className="messagemeta"><strong>Final council synthesis</strong><span>CHAIR · {m.model_name}</span></div><p>{m.content}</p></article> : m.type === "provider_error" ? <article className="providererror" key={i}><strong>{m.model_name} unavailable</strong><p>{m.error}</p></article> : m.type === "session_started" ? <div className="sessionmeta" key={i}>SESSION STARTED · {m.models?.join(" / ")}</div> : m.type === "session_stopped" ? <div className="sessionmeta" key={i}>SESSION STOPPED BY USER</div> : null)}
          {error && <div className="providererror">{error}</div>}
        </div>
        <div className="composer">
          <textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="What should the council discuss?" rows={3} disabled={busy}/>
          <div className="controls">
            <div className="selectors">
              <label>Mode <select value={mode} onChange={(e) => setMode(e.target.value)} disabled={busy}><option value="roundtable">Roundtable</option><option value="debate">Debate</option><option value="synthesis">Synthesis</option></select></label>
              <label>Rounds <select value={rounds} onChange={(e) => setRounds(Number(e.target.value))} disabled={busy}><option value={1}>1</option><option value={2}>2</option><option value={3}>3</option></select></label>
            </div>
            {busy ? <button className="stop" onClick={stopCouncil}>Stop session</button> : <button onClick={startCouncil} disabled={!prompt.trim() || providers.length === 0}>Start council</button>}
          </div>
          {!providers.length && <div className="hint">Connect at least one OpenAI-compatible provider on the API to start. Three distinct models are recommended for a proper council.</div>}
        </div>
      </section>
    </section>
    <footer>AI Council · Real provider calls only · Usage depends on each provider’s limits</footer>
  </main>;
}
