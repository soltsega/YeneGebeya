import Badge from "../Badge/Badge";
import useTranslation from "../../i18n/useTranslation";
import "./VerifiedBadge.css";

export default function VerifiedBadge({
  label,
  size = "medium",
  className = "",
}) {
  const { t } = useTranslation();
  const text = label ?? t("ui.verified");

  return (
    <span
      className={["yg-verified-badge", className].filter(Boolean).join(" ")}
      role="status"
      aria-label={text}
    >
      <svg
        className="yg-verified-badge__icon"
        viewBox="0 0 20 20"
        aria-hidden="true"
        focusable="false"
      >
        <path d="M10 1.5l2.15 1.4 2.55-.1.95 2.38 2.1 1.47-.55 2.5.55 2.5-2.1 1.47-.95 2.38-2.55-.1L10 18.5l-2.15-1.4-2.55.1-.95-2.38-2.1-1.47.55-2.5-.55-2.5 2.1-1.47.95-2.38 2.55.1L10 1.5z" />
        <path className="yg-verified-badge__check" d="M6.5 10l2.15 2.15L13.8 7" />
      </svg>
      <Badge variant="giveaway" size={size}>{text}</Badge>
    </span>
  );
}
