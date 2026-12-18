// ! Пакет 'Пользовательский интерфейс'.

import type React from "react";
import {
  isRouteErrorResponse,
  Links,
  Meta,
  Outlet,
  Scripts,
  ScrollRestoration,
} from "react-router";
import { loadLocaleAsync } from "./i18n/i18n-util.async.js";
import { i18nObject } from "./i18n/i18n-util.js";
import type { Route } from "./+types/root";
import "./app.css";
import { loadAllLocales } from "./i18n/i18n-util.sync.js";

export function Layout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <Meta />
        <Links />
      </head>
      <body>
        {children}
        <ScrollRestoration />
        <Scripts />
      </body>
    </html>
  );
}

export default function App() {
  loadAllLocales();
  return <Outlet />;
}

export function ErrorBoundary({ error }: Route.ErrorBoundaryProps) {
  let message = "Ошибка";
  let details = "Произошла непредвиденная ошибка.";
  let stack: string | undefined;

  if (isRouteErrorResponse(error)) {
    message = error.status === 404 ? "404" : "Ошибка";
    details =
      error.status === 404
        ? "Страница не найдена."
        : error.statusText || details;
  } else if (import.meta.env.DEV && error instanceof Error) {
    details = error.message;
    stack = error.stack;
  }

  return (
    <main className="mx-auto max-w-3xl px-6 py-12">
      <h1>{message}</h1>
      <p>{details}</p>
      {stack && <pre className="overflow-x-auto">{stack}</pre>}
    </main>
  );
}

let LL;

const switchLocale = async (locale: any) => {
  await loadLocaleAsync(locale);
  LL = i18nObject(locale);
};
