import { App } from "../components/App";

export function meta() {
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
