import type { Interrupt } from "@ag-ui/core";
import { type HitlPayload, isApprovalRequest, isChoiceRequest, rawInterruptValue } from "../../hitl";
import { ApprovalCard } from "./ApprovalCard";
import { ChoiceCard } from "./ChoiceCard";

/** Choisit le composant HITL selon la forme de la valeur passée à `interrupt()` côté backend. */
export function InterruptRenderer({
  interrupt,
  disabled,
  onResume,
}: {
  interrupt: Interrupt;
  disabled: boolean;
  onResume: (interrupt: Interrupt, payload: HitlPayload) => void;
}) {
  const value = rawInterruptValue(interrupt);

  if (isApprovalRequest(value)) {
    return <ApprovalCard request={value} disabled={disabled} onSubmit={(p) => onResume(interrupt, p)} />;
  }
  if (isChoiceRequest(value)) {
    return <ChoiceCard request={value} disabled={disabled} onSubmit={(p) => onResume(interrupt, p)} />;
  }
  return (
    <div className="hitl-card">
      <div className="hitl-title">Interruption non reconnue ({interrupt.reason})</div>
      <pre>{JSON.stringify(value ?? interrupt, null, 2)}</pre>
    </div>
  );
}
