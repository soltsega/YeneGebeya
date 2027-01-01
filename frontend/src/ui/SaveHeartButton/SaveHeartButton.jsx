import { useState } from "react";
import useTranslation from "../../i18n/useTranslation";
import "./SaveHeartButton.css";

export default function SaveHeartButton({
  saved,
  defaultSaved = false,
  onToggle,
  onSavedChange,
  loading = false,
  disabled = false,
  label,
  savedLabel,
  className = "",
}) {
  const { t } = useTranslation();
  const [internalSaved, setInternalSaved] = useState(defaultSaved);
  const controlled = typeof saved === "boolean";
  const isSaved = controlled ? saved : internalSaved;
  const text = isSaved
    ? (savedLabel ?? t("ui.saved"))
    : (label ?? t("ui.save"));

  async function handleClick() {
    if (disabled || loading) return;
    const nextSaved = !isSaved;
    if (!controlled) setInternalSaved(nextSaved);
    onSavedChange?.(nextSaved);
    await onToggle?.(nextSaved);
  }

  return (
    <button
      type="button"
      className={[
        "yg-save-heart",
        isSaved ? "yg-save-heart--saved" : "",
        className,
      ].filter(Boolean).join(" ")}
      aria-label={text}
      aria-pressed={isSaved}
      aria-busy={loading ? "true" : undefined}
      disabled={disabled || loading}
      onClick={handleClick}
    >
      <svg
        className="yg-save-heart__icon"
        viewBox="0 0 24 24"
        aria-hidden="true"
        focusable="false"
      >
        <path d="M12 21s-7.5-4.55-9.55-9.05C.72 8.2 2.58 4.5 6.35 4.5c2.05 0 3.58 1.13 4.65 2.45C12.07 5.63 13.6 4.5 15.65 4.5c3.77 0 5.63 3.7 3.9 7.45C17.5 16.45 12 21 12 21z" />
      </svg>
      <span>{loading ? t("ui.loading") : text}</span>
    </button>
  );
}
