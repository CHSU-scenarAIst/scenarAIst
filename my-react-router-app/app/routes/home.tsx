import type { Route } from "./+types/home";
import { App } from "../components/App";

export function meta({}: Route.MetaArgs) {
  return [
    { title: "СценарИИст" },
    { name: "description", content: "ScenarAIst — AI script generation tool" },
  ];
}

export default function Home() {
  return <App />;
}
