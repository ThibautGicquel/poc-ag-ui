import type { Message, ToolCall } from "@ag-ui/core";
import { useEffect, useRef, useState } from "react";
import { useTravelAgent } from "../useTravelAgent";
import { InterruptRenderer } from "./hitl/InterruptRenderer";

const EXAMPLE = "Trouve-moi un vol Paris → Lisbonne le 15 mars et un hôtel pour 3 nuits.";

function textOf(content: unknown): string {
  if (typeof content === "string") return content;
  if (Array.isArray(content)) {
    return content.map((part) => (part && typeof part === "object" && "text" in part ? String(part.text) : "")).join("");
  }
  return "";
}

function prettyArgs(raw: string): string {
  try {
    return JSON.stringify(JSON.parse(raw), null, 2);
  } catch {
    return raw;
  }
}

export function Chat() {
  const { messages, interrupts, running, error, sendMessage, resume, reset } = useTravelAgent();
  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);
  const waitingForHuman = interrupts.length > 0;

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, interrupts]);

  // Résultat de chaque appel d'outil, indexé par toolCallId, pour l'afficher sous l'appel.
  const toolResults = new Map<string, Message>();
  for (const m of messages) if (m.role === "tool") toolResults.set(m.toolCallId, m);

  const submit = (text: string) => {
    if (!text.trim() || running || waitingForHuman) return;
    setInput("");
    void sendMessage(text.trim());
  };

  return (
    <div className="chat">
      <header>
        <h1>Agent voyage</h1>
        <span className="subtitle">LangGraph + AG-UI · validation humaine</span>
        <button className="link" onClick={reset}>
          Nouvelle conversation
        </button>
      </header>

      <main className="messages">
        {messages.length === 0 && (
          <div className="empty">
            <p>Demandez un vol ou un hôtel. Les réservations attendront votre validation.</p>
            <button onClick={() => submit(EXAMPLE)}>{EXAMPLE}</button>
          </div>
        )}

        {messages.map((message) => (
          <MessageView key={message.id} message={message} toolResults={toolResults} />
        ))}

        {interrupts.map((interrupt) => (
          <InterruptRenderer key={interrupt.id} interrupt={interrupt} disabled={running} onResume={resume} />
        ))}

        {running && <div className="status">L'agent travaille…</div>}
        {error && <div className="error">Erreur : {error}</div>}
        <div ref={bottomRef} />
      </main>

      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          submit(input);
        }}
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={waitingForHuman ? "Répondez d'abord à la demande de l'agent ci-dessus" : "Votre message…"}
          disabled={running || waitingForHuman}
        />
        <button type="submit" disabled={running || waitingForHuman || !input.trim()}>
          Envoyer
        </button>
      </form>
    </div>
  );
}

function MessageView({ message, toolResults }: { message: Message; toolResults: Map<string, Message> }) {
  switch (message.role) {
    case "user":
      return <div className="bubble user">{textOf(message.content)}</div>;
    case "assistant":
      return (
        <>
          {textOf(message.content) && <div className="bubble assistant">{textOf(message.content)}</div>}
          {message.toolCalls?.map((call) => (
            <ToolCallView key={call.id} call={call} result={toolResults.get(call.id)} />
          ))}
        </>
      );
    case "reasoning":
      return message.content ? (
        <details className="reasoning">
          <summary>Réflexion de l'agent</summary>
          {message.content}
        </details>
      ) : null;
    default:
      // Les messages "tool" sont affichés sous leur appel ; les autres rôles ne sont pas utilisés ici.
      return null;
  }
}

function ToolCallView({ call, result }: { call: ToolCall; result?: Message }) {
  return (
    <details className="tool-call">
      <summary>
        <code>{call.function.name}</code> {result ? "✓" : "… en attente"}
      </summary>
      <pre>{prettyArgs(call.function.arguments)}</pre>
      {result && <pre className="result">{prettyArgs(textOf(result.content))}</pre>}
    </details>
  );
}
