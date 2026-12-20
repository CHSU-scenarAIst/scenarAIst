import type { Locales } from "./i18n-types";
import en from "./en";
import ru from "./ru";

export type Language = Locales;

const dictionaries: Record<Locales, Record<string, string>> = {
	en: en as Record<string, string>,
	ru: ru as Record<string, string>,
};

export function tr(key: string, locale: Language): string {
	const dict = dictionaries[locale];
	const value = dict[key];
	if (typeof value === "string") return value;
	return key;
}
