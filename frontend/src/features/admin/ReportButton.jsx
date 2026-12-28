import { useState } from "react";
import { Button, FormField, Modal } from "../../ui";
import { createReport } from "./api";
import "./admin.css";

const REASONS = [
  { value: "spam", label: "Spam or duplicate" },
  { value: "prohibited_item", label: "Prohibited item" },
  { value: "scam_fraud", label: "Scam or fraud" },
  { value: "offensive", label: "Offensive or abusive" },
  { value: "other", label: "Other" },
];

export function ReportButton({
  targetType,
  targetId,
  isAuthenticated = false,
  onRequireAuth,
  label = "Report",
  size = "small",
  variant = "secondary",
}) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("spam");
  const [details, setDetails] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState("");

  function handleOpen() {
    if (!isAuthenticated) {
      onRequireAuth?.();
      return;
    }
    setFeedback("");
    setOpen(true);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSubmitting(true);
    setFeedback("");
    try {
      await createReport({
        target_type: targetType,
        target_id: Number(targetId),
        reason,
        details: details.trim() || null,
      });
      setOpen(false);
      setDetails("");
    } catch (err) {
      setFeedback(err.message || "Could not submit report.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <Button type="button" size={size} variant={variant} onClick={handleOpen}>
        {label}
      </Button>
      <Modal
        open={open}
        onClose={() => !submitting && setOpen(false)}
        title="Submit a report"
        footer={
          <>
            <Button
              type="button"
              variant="secondary"
              onClick={() => setOpen(false)}
              disabled={submitting}
            >
              Cancel
            </Button>
            <Button type="submit" form="yg-report-form" disabled={submitting}>
              {submitting ? "Sending…" : "Submit report"}
            </Button>
          </>
        }
      >
        <form id="yg-report-form" className="yg-report-form" onSubmit={handleSubmit}>
          {feedback ? (
            <p role="alert" style={{ margin: 0, color: "#8f1d14" }}>
              {feedback}
            </p>
          ) : null}
          <FormField
            label="Reason"
            id="yg-report-reason"
            type="select"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            options={REASONS}
          />
          <FormField
            label="Details (optional)"
            id="yg-report-details"
            type="textarea"
            value={details}
            onChange={(e) => setDetails(e.target.value)}
            maxLength={500}
            rows={3}
            placeholder="Share any context that helps our moderators review this."
          />
        </form>
      </Modal>
    </>
  );
}
