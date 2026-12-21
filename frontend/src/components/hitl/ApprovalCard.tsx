import { useState } from "react";
import type { ActionRequest, ApprovalRequest, ApprovalResponse, Decision, DecisionType } from "../../hitl";

const TOOL_LABELS: Record<string, string> = {
  book_flight: "Réserver un vol",
  book_hotel: "Réserver un hôtel",
};

type Mode = "review" | "edit" | "reject";

/**
 * Validation d'un appel d'outil sensible (HumanInTheLoopMiddleware).
 * Le middleware peut regrouper plusieurs appels dans une même interruption :
 * on collecte une décision par action, puis on les renvoie toutes ensemble, dans l'ordre.
 */
export function ApprovalCard({
  request,
  disabled,
  onSubmit,
}: {
  request: ApprovalRequest;
  disabled: boolean;
  onSubmit: (response: ApprovalResponse) => void;
}) {
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const index = decisions.length;
  const action = request.action_requests[index];
  if (!action) return null;

  const allowed =
    request.review_configs.find((c) => c.action_name === action.name)?.allowed_decisions ??
    (["approve", "reject"] as DecisionType[]);

  const decide = (decision: Decision) => {
    const next = [...decisions, decision];
    if (next.length === request.action_requests.length) onSubmit({ decisions: next });
    else setDecisions(next);
  };

  return (
    <div className="hitl-card approval">
      <div className="hitl-title">
        Validation requise : {TOOL_LABELS[action.name] ?? action.name}
        {request.action_requests.length > 1 && (
          <span className="hitl-counter">
            {" "}
            ({index + 1}/{request.action_requests.length})
          </span>
        )}
      </div>
      <ActionForm key={index} action={action} allowed={allowed} disabled={disabled} onDecide={decide} />
    </div>
  );
}

function ActionForm({
  action,
  allowed,
  disabled,
  onDecide,
}: {
  action: ActionRequest;
  allowed: DecisionType[];
  disabled: boolean;
  onDecide: (decision: Decision) => void;
}) {
  const [mode, setMode] = useState<Mode>("review");
  const [draft, setDraft] = useState<Record<string, string>>(() =>
    Object.fromEntries(Object.entries(action.args).map(([k, v]) => [k, String(v)])),
  );
  const [reason, setReason] = useState("");

  const submitEdit = () => {
    // On reconvertit chaque champ dans le type de la valeur d'origine (ex. `nights` reste un nombre).
    const args = Object.fromEntries(
      Object.entries(draft).map(([key, value]) => [key, typeof action.args[key] === "number" ? Number(value) : value]),
    );
    onDecide({ type: "edit", edited_action: { name: action.name, args } });
  };

  return (
    <>
      <table className="args">
        <tbody>
          {Object.entries(action.args).map(([key, value]) => (
            <tr key={key}>
              <th>{key}</th>
              <td>
                {mode === "edit" ? (
                  <input
                    type={typeof value === "number" ? "number" : "text"}
                    value={draft[key]}
                    onChange={(e) => setDraft({ ...draft, [key]: e.target.value })}
                  />
                ) : (
                  String(value)
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {mode === "reject" && (
        <input
          className="reason"
          placeholder="Motif du refus (transmis à l'agent)"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          autoFocus
        />
      )}

      <div className="hitl-actions">
        {mode === "review" && (
          <>
            {allowed.includes("approve") && (
              <button className="primary" disabled={disabled} onClick={() => onDecide({ type: "approve" })}>
                Approuver
              </button>
            )}
            {allowed.includes("edit") && (
              <button disabled={disabled} onClick={() => setMode("edit")}>
                Modifier
              </button>
            )}
            {allowed.includes("reject") && (
              <button className="danger" disabled={disabled} onClick={() => setMode("reject")}>
                Refuser
              </button>
            )}
          </>
        )}
        {mode === "edit" && (
          <>
            <button className="primary" disabled={disabled} onClick={submitEdit}>
              Valider les modifications
            </button>
            <button onClick={() => setMode("review")}>Annuler</button>
          </>
        )}
        {mode === "reject" && (
          <>
            <button
              className="danger"
              disabled={disabled}
              onClick={() => onDecide(reason.trim() ? { type: "reject", message: reason.trim() } : { type: "reject" })}
            >
              Confirmer le refus
            </button>
            <button onClick={() => setMode("review")}>Annuler</button>
          </>
        )}
      </div>
    </>
  );
}
