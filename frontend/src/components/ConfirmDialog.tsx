"use client";

import { FormEvent, useState } from "react";

type Props = {
  title: string;
  description: string;
  confirmLabel: string;
  onClose: () => void;
  onConfirm: (value: string) => Promise<void>;
  initialValue?: string;
  inputLabel?: string;
  danger?: boolean;
};

export default function ConfirmDialog({ title, description, confirmLabel, onClose, onConfirm,
  initialValue = "", inputLabel, danger = false }: Props) {
  const [value, setValue] = useState(initialValue);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true); setError("");
    try { await onConfirm(value); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Action failed"); }
    finally { setBusy(false); }
  }

  return <div className="dialog-backdrop" onMouseDown={event => { if (!busy && event.target === event.currentTarget) onClose(); }}>
    <div role="dialog" aria-modal="true" aria-labelledby="confirm-dialog-title" className="dialog-card"
      onKeyDown={event => { if (event.key === "Escape" && !busy) onClose(); }}>
      <form onSubmit={submit}>
        <h2 id="confirm-dialog-title">{title}</h2>
        <p>{description}</p>
        {inputLabel && <label className="dialog-field">{inputLabel}
          <input autoFocus value={value} onChange={event => setValue(event.target.value)} maxLength={120} required />
        </label>}
        {error && <div className="alert-error" role="alert">{error}</div>}
        <div className="dialog-actions"><button type="button" className="outline-button" onClick={onClose} disabled={busy}>Cancel</button>
          <button type="submit" className={danger ? "dialog-danger" : "button-primary"} disabled={busy || !!inputLabel && !value.trim()}>
            {busy ? "Please wait…" : confirmLabel}</button></div>
      </form>
    </div>
  </div>;
}
