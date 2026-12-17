import type { Route } from "./+types/home";
import { App } from "../components/App";

export function meta(_args: Route.MetaArgs) {
  return [
    { title: "СценарИИст" },
    {
      name: "description",
      content: "Интерфейс приложения для создания сценариев с помощью ИИ.",
    },
  ];
}

export default function Home() {
  return <App />;
}
