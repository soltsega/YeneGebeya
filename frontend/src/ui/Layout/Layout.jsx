import "./Layout.css";
import { useContext, useState } from "react";
import { I18nContext } from "../../i18n/I18nContext";
import useTranslation from "../../i18n/useTranslation";

export default function Layout({
  children,
  variant = "app",
  header,
  navigation,
  bottomNavigation,
  navigationLabel,
  bottomNavigationLabel,
  mainId = "main-content",
  className = "",
}) {
  const i18n = useContext(I18nContext);
  const { t } = useTranslation();
  const [languageMenuOpen, setLanguageMenuOpen] = useState(false);
  const classNames = ["yg-layout", `yg-layout--${variant}`, className].filter(Boolean).join(" ");
  const setLanguage = i18n?.setLanguage;

  function chooseLanguage(language) {
    setLanguage?.(language);
    setLanguageMenuOpen(false);
  }

  return (
    <div className={classNames}>
      <a
        className="yg-layout__skip-link"
        href={`#${mainId}`}
        onClick={(event) => {
          event.preventDefault();
          document.getElementById(mainId)?.focus();
        }}
      >
        {t("ui.skipToContent")}
      </a>
      {header ? (
        <header className="yg-layout__header">
          <div className="yg-layout__header-row">
            <div className="yg-layout__header-content">{header}</div>
            {setLanguage ? (
              <div className="yg-layout__language">
                <button
                  type="button"
                  className="yg-layout__language-toggle"
                  aria-expanded={languageMenuOpen}
                  aria-label={t("ui.language")}
                  onClick={() => setLanguageMenuOpen((open) => !open)}
                >
                  EN | አማ
                </button>
                {languageMenuOpen ? (
                  <div className="yg-layout__language-menu" role="menu">
                    <button type="button" role="menuitem" onClick={() => chooseLanguage("en")}>
                      EN · {t("ui.english")}
                    </button>
                    <button type="button" role="menuitem" onClick={() => chooseLanguage("am")}>
                      አማ · {t("ui.amharic")}
                    </button>
                    <button type="button" role="menuitem" onClick={() => chooseLanguage("om")}>
                      OM · {t("ui.oromo")}
                    </button>
                  </div>
                ) : null}
              </div>
            ) : null}
          </div>
        </header>
      ) : (
        setLanguage ? (
          <header className="yg-layout__header">
            <div className="yg-layout__header-row yg-layout__header-row--language-only">
              <div className="yg-layout__language">
                <button
                  type="button"
                  className="yg-layout__language-toggle"
                  aria-expanded={languageMenuOpen}
                  aria-label={t("ui.language")}
                  onClick={() => setLanguageMenuOpen((open) => !open)}
                >
                  EN | አማ
                </button>
                {languageMenuOpen ? (
                  <div className="yg-layout__language-menu" role="menu">
                    <button type="button" role="menuitem" onClick={() => chooseLanguage("en")}>EN · {t("ui.english")}</button>
                    <button type="button" role="menuitem" onClick={() => chooseLanguage("am")}>አማ · {t("ui.amharic")}</button>
                    <button type="button" role="menuitem" onClick={() => chooseLanguage("om")}>OM · {t("ui.oromo")}</button>
                  </div>
                ) : null}
              </div>
            </div>
          </header>
        ) : null
      )}
      {navigation ? (
        <nav
          className="yg-layout__navigation"
          aria-label={navigationLabel ?? t("ui.primaryNavigation")}
        >
          {navigation}
        </nav>
      ) : null}
      <main className="yg-layout__main" id={mainId} tabIndex="-1">
        {children}
      </main>
      {bottomNavigation ? (
        <nav
          className="yg-layout__bottom-navigation"
          aria-label={bottomNavigationLabel ?? t("ui.primaryTabs")}
        >
          {bottomNavigation}
        </nav>
      ) : null}
    </div>
  );
}
