import { useEffect, useState } from "react";
import { Badge, Button, Card, FormField, Modal } from "../../ui";
import useTranslation from "../../i18n/useTranslation";
import { giveawayApi } from "./api";
import GiveawayInterestList from "./GiveawayInterestList";
import "./GiveawayPanel.css";

export default function GiveawayPanel({
  listing,
  api = giveawayApi,
  viewerActions,
  accessToken,
  authenticated = false,
  onLogin,
  onStateChange,
  isOwner = Boolean(viewerActions?.isOwner),
  isSelectedRecipient = Boolean(viewerActions?.isSelectedRecipient),
}) {
  const { t } = useTranslation();
  const [interests, setInterests] = useState([]);
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(Boolean(isOwner));
  const [error, setError] = useState("");
  const [busyAction, setBusyAction] = useState("");
  const [handoverCompleted, setHandoverCompleted] = useState(false);
  const [confirmAction, setConfirmAction] = useState("");
  const [interestRecorded, setInterestRecorded] = useState(
    Boolean(viewerActions?.interest),
  );

  const selectedInterest = interests.find((interest) => interest.selected);
  const selectedRecipientId =
    selectedInterest?.user_id ?? listing?.selected_recipient_id ?? null;

  useEffect(() => {
    if (!isOwner || !listing?.id) return undefined;

    let active = true;

    api
      .listInterests(listing.id, accessToken)
      .then((items) => {
        if (active) setInterests(items);
      })
      .catch((requestError) => {
        if (active) setError(requestError.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [api, isOwner, listing?.id, accessToken]);

  async function runAction(action, operation) {
    setBusyAction(action);
    setError("");

    try {
      await operation();
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setBusyAction("");
    }
  }

  async function expressInterest() {
    await runAction("interest", async () => {
      await api.expressInterest(listing.id, note, accessToken);
      setInterestRecorded(true);
      onStateChange?.();
    });
  }

  async function withdrawInterest() {
    await runAction("withdraw", async () => {
      await api.withdrawInterest(listing.id, accessToken);
      setInterestRecorded(false);
      onStateChange?.();
    });
  }

  async function selectRecipient(userId) {
    await runAction(`select:${userId}`, async () => {
      await api.selectRecipient(listing.id, userId, accessToken);
      const nextInterests = await api.listInterests(listing.id, accessToken);
      setInterests(nextInterests);
      onStateChange?.();
    });
  }

  async function handover() {
    await runAction("handover", async () => {
      await api.handover(listing.id, accessToken);
      setHandoverCompleted(true);
      setInterests([]);
      setConfirmAction("");
      onStateChange?.();
    });
  }

  async function cancelSelection() {
    await runAction("cancel", async () => {
      await api.cancelSelection(listing.id, accessToken);

      setInterests((current) =>
        current.map((interest) => ({ ...interest, selected: false })),
      );
      setConfirmAction("");
      onStateChange?.();
    });
  }

  if (!listing || listing.type !== "giveaway") return null;

  if (listing.removed) {
    return (
      <Card variant="exchange">
        <strong>{t("giveaway.giveawayUnavailable")}</strong>
        <p>{t("giveaway.giveawayNoLongerAvailable")}</p>
      </Card>
    );
  }

  if (isOwner) {
    if (loading) {
      return <p role="status">{t("giveaway.loadingInterestedPeople")}</p>;
    }

    if (handoverCompleted || listing.status === "unavailable") {
      return (
        <Card variant="exchange">
          <strong>{t("giveaway.completed")}</strong>
          <p>{t("giveaway.markedGivenAway")}</p>
        </Card>
      );
    }

    return (
      <>
        <section className="giveaway-panel" aria-labelledby="giveaway-interests-heading">
          <h2 id="giveaway-interests-heading">{t("giveaway.interestedPeople")}</h2>
          <Badge variant="giveaway">{t("giveaway.giveAway")}</Badge>

          <GiveawayInterestList
            interests={interests}
            selectedRecipientId={selectedRecipientId}
            onSelectRecipient={selectRecipient}
            onHandover={() => setConfirmAction("handover")}
            onCancelSelection={() => setConfirmAction("cancel")}
            busyAction={busyAction}
            error={error}
          />
        </section>
        <Modal
          open={Boolean(confirmAction)}
          title={
            confirmAction === "handover"
              ? t("giveaway.confirmHandover")
              : t("giveaway.confirmCancel")
          }
          description={
            confirmAction === "handover"
              ? t("giveaway.handoverQuestion")
              : t("giveaway.cancelQuestion")
          }
          onClose={() => setConfirmAction("")}
          footer={
            <>
              <Button
                variant="secondary"
                onClick={() => setConfirmAction("")}
                disabled={Boolean(busyAction)}
              >
                {t("giveaway.cancel")}
              </Button>
              <Button
                variant={confirmAction === "cancel" ? "secondary" : "primary"}
                loading={busyAction === confirmAction}
                onClick={() =>
                  confirmAction === "handover" ? handover() : cancelSelection()
                }
              >
                {t("giveaway.confirm")}
              </Button>
            </>
          }
        >
          <p>{confirmAction === "handover"
            ? t("giveaway.handoverQuestion")
            : t("giveaway.cancelQuestion")}</p>
        </Modal>
      </>
    );
  }

  if (isSelectedRecipient) {
    if (listing.status === "unavailable") {
      return (
        <Card variant="exchange">
          <strong>{t("giveaway.handoverCompleted")}</strong>
        </Card>
      );
    }
    return (
      <Card variant="exchange">
        <strong>{t("giveaway.selectedRecipient")}</strong>
        <p>{t("giveaway.safetyNote")}</p>
      </Card>
    );
  }

  if (listing.status !== "available") return null;

  if (!authenticated) {
    return (
      <Card>
        <strong>{t("giveaway.interestedPrompt")}</strong>
        <p>{t("giveaway.signInPrompt")}</p>
        <Button type="button" onClick={onLogin} disabled={!onLogin}>
          {t("giveaway.interested")}
        </Button>
      </Card>
    );
  }

  return (
    <Card variant="exchange">
      {interestRecorded ? (
        <>
          <strong>{t("giveaway.interestRecorded")}</strong>

          <Button
            variant="outline"
            onClick={withdrawInterest}
            loading={busyAction === "withdraw"}
            disabled={Boolean(busyAction)}
          >
            {t("giveaway.withdrawInterest")}
          </Button>
        </>
      ) : (
        <>
          <FormField
            label={t("giveaway.noteOptional")}
            name={`giveaway-note-${listing.id}`}
            type="textarea"
            value={note}
            onChange={(event) => setNote(event.target.value)}
            helperText={t("giveaway.noteHelper")}
            error={
              note.length > 300 ? t("giveaway.noteTooLong") : undefined
            }
          />

          {error ? (
            <p role="alert" className="giveaway-panel__error">
              {error}
            </p>
          ) : null}

          <Button
            onClick={expressInterest}
            loading={busyAction === "interest"}
            disabled={note.length > 300 || Boolean(busyAction)}
          >
            {t("giveaway.interested")}
          </Button>
        </>
      )}
    </Card>
  );
}
