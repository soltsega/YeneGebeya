import { useEffect, useMemo, useState } from "react";
import en from "./en.json";
import am from "./am.json";
import om from "./om.json";
import { I18nContext, SUPPORTED_LANGUAGES } from "./I18nContext";

const translations = { en, am, om };
const STORAGE_KEY = "yg_language";

function readStoredLanguage() {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    return SUPPORTED_LANGUAGES.includes(stored) ? stored : "en";
  } catch {
    return "en";
  }
}

function interpolate(template, values = {}) {
  return Object.entries(values).reduce(
    (text, [key, value]) =>
      text.replaceAll(`{{${key}}}`, String(value)),
    template,
  );
}

export default function I18nProvider({ children, initialLanguage }) {
  const [language, setLanguageState] = useState(
    () =>
      SUPPORTED_LANGUAGES.includes(initialLanguage)
        ? initialLanguage
        : readStoredLanguage(),
  );

  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  const setLanguage = (nextLanguage) => {
    const safeLanguage = SUPPORTED_LANGUAGES.includes(nextLanguage)
      ? nextLanguage
      : "en";
    setLanguageState(safeLanguage);
    try {
      window.localStorage.setItem(STORAGE_KEY, safeLanguage);
    } catch {
      // Restricted browser storage should not prevent language switching.
    }
  };

  const value = useMemo(() => {
    const t = (key, values) => {
      const parts = key.split(".");
      let result = translations[language];
      for (const part of parts) {
        if (!result || typeof result !== "object" || !(part in result)) {
          result = undefined;
          break;
        }
        result = result[part];
      }

      if (typeof result !== "string") {
        let fallback = translations.en;
        for (const part of parts) {
          if (!fallback || typeof fallback !== "object" || !(part in fallback)) {
            fallback = undefined;
            break;
          }
          fallback = fallback[part];
        }
        result = typeof fallback === "string" ? fallback : key;
      }

      return interpolate(result, values);
    };

    return { language, setLanguage, t };
  }, [language]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

