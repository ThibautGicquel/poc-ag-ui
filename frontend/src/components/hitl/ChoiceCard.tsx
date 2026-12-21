import { useState } from "react";
import type { ChoiceRequest, ChoiceResponse } from "../../hitl";

/** Question posée par l'agent via l'outil `ask_user` : options cliquables et/ou réponse libre. */
export function ChoiceCard({
  request,
  disabled,
  onSubmit,
}: {
  request: ChoiceRequest;
  disabled: boolean;
  onSubmit: (response: ChoiceResponse) => void;
}) {
  const [freeText, setFreeText] = useState("");

  return (
    <div className="hitl-card choice">
      <div className="hitl-title">{request.question}</div>
      {request.options.length > 0 && (
        <div className="options">
          {request.options.map((option) => (
            <button key={option} disabled={disabled} onClick={() => onSubmit({ answer: option })}>
              {option}
            </button>
          ))}
        </div>
      )}
      {request.allow_free_text && (
        <form
          className="free-text"
          onSubmit={(e) => {
            e.preventDefault();
            if (freeText.trim()) onSubmit({ answer: freeText.trim() });
          }}
        >
          <input
            placeholder={request.options.length > 0 ? "Autre réponse…" : "Votre réponse…"}
            value={freeText}
            onChange={(e) => setFreeText(e.target.value)}
            autoFocus={request.options.length === 0}
          />
          <button type="submit" disabled={disabled || !freeText.trim()}>
            Envoyer
          </button>
        </form>
      )}
    </div>
  );
}
