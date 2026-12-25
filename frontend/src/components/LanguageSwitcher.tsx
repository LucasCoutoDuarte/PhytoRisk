import { useTranslation } from "react-i18next";

import { LANGUAGES } from "../i18n";

export function LanguageSwitcher() {
  const { t, i18n } = useTranslation();
  return (
    <div role="group" aria-label={t("language.label")} className="flex rounded-lg bg-forest-800 p-0.5">
      {LANGUAGES.map((language) => {
        const active = i18n.resolvedLanguage === language;
        return (
          <button
            key={language}
            type="button"
            lang={language}
            title={t(`language.${language}`)}
            aria-label={t(`language.${language}`)}
            aria-pressed={active}
            onClick={() => void i18n.changeLanguage(language)}
            className={`rounded-md px-2.5 py-1 text-sm font-medium uppercase focus-visible:outline-white ${
              active ? "bg-white text-forest-900" : "text-forest-100 hover:bg-forest-700"
            }`}
          >
            {language}
          </button>
        );
      })}
    </div>
  );
}
