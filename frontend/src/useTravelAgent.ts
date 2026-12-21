import { HttpAgent, type RunAgentParameters } from "@ag-ui/client";
import type { Interrupt, Message } from "@ag-ui/core";
import { useCallback, useEffect, useState } from "react";
import type { HitlPayload } from "./hitl";

const AGENT_URL = import.meta.env.VITE_AGENT_URL ?? "http://localhost:8000/agent";

function createAgent(): HttpAgent {
  // Un threadId par conversation : LangGraph y rattache son checkpoint, ce qui
  // permet de reprendre le graphe là où il s'est interrompu.
  return new HttpAgent({ url: AGENT_URL, threadId: crypto.randomUUID() });
}

/**
 * Connecte l'UI à l'agent AG-UI.
 *
 * HttpAgent applique lui-même les événements du flux (TEXT_MESSAGE_*, TOOL_CALL_*,
 * REASONING_*...) à `agent.messages` ; on se contente de recopier cette liste
 * dans l'état React et de capter la fin de run (succès ou interruption).
 */
export function useTravelAgent() {
  const [agent, setAgent] = useState(createAgent);
  const [messages, setMessages] = useState<Message[]>([]);
  const [interrupts, setInterrupts] = useState<Interrupt[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const subscription = agent.subscribe({
      onMessagesChanged: ({ messages }) => setMessages([...messages]),
      onRunFinishedEvent: (params) => {
        setInterrupts(params.outcome === "interrupt" ? params.interrupts : []);
      },
      onRunErrorEvent: ({ event }) => setError(event.message),
      onRunFailed: ({ error }) => setError(error.message),
    });
    return () => subscription.unsubscribe();
  }, [agent]);

  const run = useCallback(
    async (parameters?: RunAgentParameters) => {
      setError(null);
      setRunning(true);
      try {
        await agent.runAgent(parameters);
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        setRunning(false);
      }
    },
    [agent],
  );

  const sendMessage = useCallback(
    async (text: string) => {
      agent.addMessage({ id: crypto.randomUUID(), role: "user", content: text });
      await run();
    },
    [agent, run],
  );

  /** Répond à l'interruption en cours : nouveau run sur le même thread avec `resume`. */
  const resume = useCallback(
    async (interrupt: Interrupt, payload: HitlPayload) => {
      setInterrupts([]);
      await run({ resume: [{ interruptId: interrupt.id, status: "resolved", payload }] });
    },
    [run],
  );

  const reset = useCallback(() => {
    agent.abortRun();
    setAgent(createAgent());
    setMessages([]);
    setInterrupts([]);
    setError(null);
    setRunning(false);
  }, [agent]);

  return { messages, interrupts, running, error, sendMessage, resume, reset };
}
