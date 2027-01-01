import { useContext } from "react";
import { I18nContext } from "./I18nContext";

export default function useTranslation() {
  const context = useContext(I18nContext);
  if (!context) {
    return {
      language: "en",
      setLanguage: () => {},
      t: (key, values) => {
        const fallbacks = {
          "ui.loading": "Loading...",
          "ui.skipToContent": "Skip to content",
          "ui.primaryNavigation": "Primary navigation",
          "ui.primaryTabs": "Primary tabs",
          "ui.verified": "Verified",
          "ui.save": "Save",
          "ui.saved": "Saved",
          "ui.rating": "{{value}} rating",
          "giveaway.giveawayUnavailable": "Giveaway unavailable",
          "giveaway.giveawayNoLongerAvailable": "This giveaway is no longer available.",
          "giveaway.loadingInterestedPeople": "Loading interested people...",
          "giveaway.completed": "Giveaway completed",
          "giveaway.markedGivenAway": "This giveaway has been marked as given away.",
          "giveaway.interestedPeople": "Interested people",
          "giveaway.giveAway": "Give away",
          "giveaway.handoverCompleted": "Giveaway handover completed",
          "giveaway.selectedRecipient": "You were selected",
          "giveaway.safetyNote": "Meet in a public place and check the item before handover.",
          "giveaway.interestedPrompt": "Interested in this giveaway?",
          "giveaway.signInPrompt": "Sign in to express interest.",
          "giveaway.interested": "I'm interested",
          "giveaway.interestRecorded": "Interest recorded",
          "giveaway.withdrawInterest": "Withdraw interest",
          "giveaway.noteOptional": "Note (optional)",
          "giveaway.noteHelper": "Maximum 300 characters",
          "giveaway.noteTooLong": "Note must be 300 characters or fewer",
          "giveaway.noInterestedPeople": "No interested people",
          "giveaway.emptyInterestedPeople": "When someone expresses interest, they will appear here.",
          "giveaway.interestedStatus": "Interested",
          "giveaway.selected": "Selected",
          "giveaway.markAsGiven": "Mark as given",
          "giveaway.cancelSelection": "Cancel selection",
          "giveaway.choose": "Choose",
          "giveaway.confirmHandover": "Confirm handover",
          "giveaway.confirmCancel": "Cancel recipient selection",
          "giveaway.handoverQuestion": "Mark this giveaway as handed over?",
          "giveaway.cancelQuestion": "Cancel the selected recipient and return this giveaway to available?",
          "giveaway.confirm": "Confirm",
          "giveaway.cancel": "Cancel",
        };
        let text = fallbacks[key] ?? key;
        if (key === "giveaway.interestedPerson") {
          text = `Interested person #${values?.id ?? ""}`;
        }
        for (const [name, value] of Object.entries(values ?? {})) {
          text = text.replaceAll(`{{${name}}}`, String(value));
        }
        return text;
      },
    };
  }
  return context;
}
