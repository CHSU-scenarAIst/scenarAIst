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
import type { Route } from "./+types/root";
import { useI18nOptional } from "./i18n/i18n-helper";
import "./app.css";

export const links = () => [
  { rel: "icon", href: "/favicon.ico" },
];

export function Layout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="ru">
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
  return <Outlet />;
}

export function ErrorBoundary({ error }: Route.ErrorBoundaryProps) {
  const { t } = useI18nOptional();
  let message = t("Error.Title");
  let details = t("Error.Details");
  let stack: string | undefined;

  if (isRouteErrorResponse(error)) {
    message = error.status === 404 ? "404" : t("Error.Title");
    details =
      error.status === 404
        ? t("Error.NotFound.Details")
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
