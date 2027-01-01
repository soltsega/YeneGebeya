import { useId } from "react";
import useTranslation from "../../i18n/useTranslation";
import "./RatingStars.css";

export default function RatingStars({
  value = 0,
  max = 5,
  showStars = true,
  showValue = true,
  className = "",
  ariaLabel,
}) {
  const { t } = useTranslation();
  const ratingId = useId().replace(/:/g, "");
  const safeValue = Math.max(0, Math.min(max, Number(value) || 0));
  const label =
    ariaLabel ??
    t("ui.rating", { value: safeValue.toFixed(safeValue % 1 === 0 ? 1 : 1) });

  return (
    <span
      className={["yg-rating-stars", className].filter(Boolean).join(" ")}
      role="img"
      aria-label={label}
    >
      {showStars ? (
        <span className="yg-rating-stars__stars" aria-hidden="true">
          {Array.from({ length: max }, (_, index) => {
            const fill = Math.max(0, Math.min(1, safeValue - index));
            const clipId = `${ratingId}-${index}`;
            return (
              <span className="yg-rating-stars__star" key={index}>
                <svg viewBox="0 0 24 24" focusable="false">
                  <defs>
                    <clipPath id={clipId}>
                      <rect width={24 * fill} height="24" />
                    </clipPath>
                  </defs>
                  <path
                    className="yg-rating-stars__star-empty"
                    d="M12 2.8l2.73 5.53 6.1.89-4.42 4.31 1.04 6.08L12 17l-5.45 2.61 1.04-6.08-4.42-4.31 6.1-.89L12 2.8z"
                  />
                  {fill > 0 ? (
                    <path
                      className="yg-rating-stars__star-fill"
                      d="M12 2.8l2.73 5.53 6.1.89-4.42 4.31 1.04 6.08L12 17l-5.45 2.61 1.04-6.08-4.42-4.31 6.1-.89L12 2.8z"
                      clipPath={`url(#${clipId})`}
                    />
                  ) : null}
                </svg>
              </span>
            );
          })}
        </span>
      ) : null}
      {showValue ? (
        <span className="yg-rating-stars__value">
          {safeValue.toFixed(1)}
        </span>
      ) : null}
    </span>
  );
}
