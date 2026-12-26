import {
  createContext,
  createElement,
  useContext,
  useMemo,
  useState,
} from "react";
import type { Dispatch, ReactNode, SetStateAction } from "react";
import en from "./en";
import ru from "./ru";

export type Language = "ru" | "en";
export type TranslationKey = keyof typeof ru;
export type TranslationValues = Readonly<Record<string, string | number>>;

type TranslationDictionary = Record<TranslationKey, string>;

const translations: Record<Language, TranslationDictionary> = {
  ru,
  en,
};

interface I18nContextValue {
  language: Language;
  setLanguage: Dispatch<SetStateAction<Language>>;
  t: (key: TranslationKey, values?: TranslationValues) => string;
}

const I18nContext = createContext<I18nContextValue | null>(null);

export function I18nProvider({
  children,
}: Readonly<{ children: ReactNode }>): React.JSX.Element {
  const [language, setLanguage] = useState<Language>("ru");

  const value = useMemo<I18nContextValue>(
    () => ({
      language,
      setLanguage,
      t(key, values): string {
        return Object.entries(values ?? {}).reduce(
          (text, [name, replacement]) =>
            text.replaceAll("{{" + name + "}}", String(replacement)),
          translations[language][key],
        );
      },
    }),
    [language],
  );

  return createElement(I18nContext.Provider, { value }, children);
}

export function useI18n(): I18nContextValue {
  const context = useContext(I18nContext);
  if (!context) {
    throw new Error("useI18n must be used within I18nProvider.");
  }
  return context;
}

const fallback: I18nContextValue = {
  language: "ru",
  setLanguage: () => undefined,
  t: (key) => translations.ru[key],
};

export function useI18nOptional(): I18nContextValue {
  return useContext(I18nContext) ?? fallback;
}
