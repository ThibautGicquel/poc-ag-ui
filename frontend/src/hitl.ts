/**
 * Contrat HITL entre le backend LangGraph et l'UI.
 *
 * Le backend (ag-ui-langgraph) termine un run interrompu par
 * RUN_FINISHED.outcome = { type: "interrupt", interrupts: Interrupt[] }.
 * La valeur passée à `interrupt()` côté Python se trouve dans
 * `interrupt.metadata.langgraph.raw`. Deux formes existent dans ce POC :
 *  - ApprovalRequest : produite par HumanInTheLoopMiddleware (book_flight, book_hotel)
 *  - ChoiceRequest   : produite par l'outil `ask_user`
 *
 * La réponse est renvoyée dans un nouveau run :
 * RunAgentInput.resume = [{ interruptId, status: "resolved", payload }],
 * et ag-ui-langgraph la transmet à LangGraph sous la forme Command(resume=payload).
 */
import type { Interrupt } from "@ag-ui/core";

export type DecisionType = "approve" | "edit" | "reject" | "respond";

export interface ActionRequest {
  name: string;
  args: Record<string, unknown>;
  description?: string;
}

export interface ReviewConfig {
  action_name: string;
  allowed_decisions: DecisionType[];
}

export interface ApprovalRequest {
  action_requests: ActionRequest[];
  review_configs: ReviewConfig[];
}

export interface ChoiceRequest {
  type: "choice";
  question: string;
  options: string[];
  allow_free_text: boolean;
}

export type Decision =
  | { type: "approve" }
  | { type: "edit"; edited_action: { name: string; args: Record<string, unknown> } }
  | { type: "reject"; message?: string };

/** Payload de reprise attendu par HumanInTheLoopMiddleware : une décision par action, dans l'ordre. */
export interface ApprovalResponse {
  decisions: Decision[];
}

/** Payload de reprise attendu par l'outil `ask_user`. */
export interface ChoiceResponse {
  answer: string;
}

export type HitlPayload = ApprovalResponse | ChoiceResponse;

export function rawInterruptValue(interrupt: Interrupt): unknown {
  const langgraph = interrupt.metadata?.langgraph as { raw?: unknown } | undefined;
  return langgraph?.raw;
}

export function isApprovalRequest(value: unknown): value is ApprovalRequest {
  return typeof value === "object" && value !== null && Array.isArray((value as ApprovalRequest).action_requests);
}

export function isChoiceRequest(value: unknown): value is ChoiceRequest {
  return typeof value === "object" && value !== null && (value as ChoiceRequest).type === "choice";
}
