import "./Button.css";
import useTranslation from "../../i18n/useTranslation";

export default function Button({
  children,
  variant = "primary",
  size = "medium",
  fullWidth = false,
  loading = false,
  disabled = false,
  type = "button",
  className = "",
  startIcon,
  endIcon,
  ...props
}) {
  const { t } = useTranslation();
  const classes = [
    "yg-button",
    `yg-button--${variant}`,
    `yg-button--${size}`,
    fullWidth ? "yg-button--full" : "",
    className,
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <button
      {...props}
      type={type}
      className={classes}
      disabled={disabled || loading}
      aria-busy={loading ? "true" : undefined}
    >
      {loading && <span className="yg-button__spinner" aria-hidden="true" />}
      {!loading && startIcon ? <span className="yg-button__icon">{startIcon}</span> : null}
      <span>{loading ? t("ui.loading") : children}</span>
      {!loading && endIcon ? <span className="yg-button__icon">{endIcon}</span> : null}
    </button>
  );
}
