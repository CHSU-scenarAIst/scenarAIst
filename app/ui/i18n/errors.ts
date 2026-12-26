import type { TranslationKey, TranslationValues } from "./i18n-helper";

export class LocalizedError extends Error {
  readonly key: TranslationKey;
  readonly values?: TranslationValues;

  constructor(key: TranslationKey, values?: TranslationValues) {
    super(key);
    this.name = "LocalizedError";
    this.key = key;
    this.values = values;
  }
}

export function errorMessage(
  error: unknown,
  t: (key: TranslationKey, values?: TranslationValues) => string,
): string {
  if (error instanceof LocalizedError) return t(error.key, error.values);
  if (error instanceof Error) return error.message;
  return t("Error.Unknown");
}
