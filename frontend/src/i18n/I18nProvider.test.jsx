import { fireEvent, render, screen } from "@testing-library/react";
import I18nProvider from "./I18nProvider";
import { SUPPORTED_LANGUAGES } from "./I18nContext";
import useTranslation from "./useTranslation";

function LanguageProbe() {
  const { language, setLanguage, t } = useTranslation();
  return (
    <>
      <span>{language}</span>
      <button type="button" onClick={() => setLanguage("am")}>
        {t("ui.amharic")}
      </button>
      <button type="button" onClick={() => setLanguage("om")}>
        Oromo
      </button>
    </>
  );
}

describe("I18nProvider", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  test("supports all three official locales and persists changes", () => {
    expect(SUPPORTED_LANGUAGES).toEqual(["en", "am", "om"]);
    render(
      <I18nProvider>
        <LanguageProbe />
      </I18nProvider>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Amharic" }));
    expect(window.localStorage.getItem("yg_language")).toBe("am");
    expect(screen.getByText("am")).toBeVisible();

    fireEvent.click(screen.getByRole("button", { name: "Oromo" }));
    expect(window.localStorage.getItem("yg_language")).toBe("om");
  });

  test("falls back to English for invalid persisted values", () => {
    window.localStorage.setItem("yg_language", "invalid");
    render(
      <I18nProvider>
        <LanguageProbe />
      </I18nProvider>,
    );
    expect(screen.getByText("en")).toBeVisible();
  });

  test("missing keys fall back to English or the key", () => {
    function MissingProbe() {
      const { t } = useTranslation();
      return (
        <>
          <span>{t("ui.verified")}</span>
          <span>{t("missing.key")}</span>
        </>
      );
    }
    render(
      <I18nProvider>
        <MissingProbe />
      </I18nProvider>,
    );
    expect(screen.getByText("Verified")).toBeVisible();
    expect(screen.getByText("missing.key")).toBeVisible();
  });
});
