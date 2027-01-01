import { Badge, Button, Card } from "../../ui";
import useTranslation from "../../i18n/useTranslation";
import "./GiveawayInterestList.css";

export default function GiveawayInterestList({
  interests = [],
  selectedRecipientId = null,
  onSelectRecipient,
  onHandover,
  onCancelSelection,
  busyAction = "",
  error = "",
}) {
  const { t } = useTranslation();
  if (interests.length === 0) {
    return (
      <div className="giveaway-interest-list">
        {error && (
          <p className="giveaway-interest-list__error" role="alert">
            {error}
          </p>
        )}
        <h3>{t("giveaway.noInterestedPeople")}</h3>
        <p>{t("giveaway.emptyInterestedPeople")}</p>
      </div>
    );
  }

  return (
    <div className="giveaway-interest-list">
      {error && (
        <p className="giveaway-interest-list__error" role="alert">
          {error}
        </p>
      )}

      <div className="giveaway-interest-list__items">
        {interests.map((interest) => {
          const user = interest.user ?? {};
          const userId = interest.user_id ?? user.id;
          const isSelected = interest.selected || userId === selectedRecipientId;
          const isBusy = Boolean(busyAction);
          const isSelecting = busyAction === `select:${userId}`;

          return (
            <Card key={interest.id}>
              <div className="giveaway-interest-list__row">
                <div className="giveaway-interest-list__person">
                  <strong>{user.display_name || t("giveaway.interestedPerson", { id: userId })}</strong>

                  {user.area && <p>{user.area}</p>}
                  {interest.note && <p>{interest.note}</p>}
                </div>

                {isSelected ? (
                  <Badge variant="accepted">{t("giveaway.selected")}</Badge>
                ) : (
                  <Badge variant="giveaway">{t("giveaway.interestedStatus")}</Badge>
                )}
              </div>

              {isSelected ? (
                <div className="giveaway-interest-list__actions">
                  <Button type="button" disabled={isBusy} onClick={onHandover}>
                    {busyAction === "handover" ? t("ui.loading") : t("giveaway.markAsGiven")}
                  </Button>

                  <Button
                    type="button"
                    variant="secondary"
                    disabled={isBusy}
                    onClick={onCancelSelection}
                  >
                    {busyAction === "cancel" ? t("ui.loading") : t("giveaway.cancelSelection")}
                  </Button>
                </div>
              ) : (
                <div className="giveaway-interest-list__actions">
                  <Button
                    type="button"
                    disabled={isBusy}
                    onClick={() => onSelectRecipient(userId)}
                  >
                    {isSelecting ? t("ui.loading") : t("giveaway.choose")}
                  </Button>
                </div>
              )}
            </Card>
          );
        })}
      </div>
    </div>
  );
}
