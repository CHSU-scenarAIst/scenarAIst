import type React from "react";
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

interface MarkdownTextProps {
  text: string;
}

const COMPONENTS: Components = {
  a: ({ children, ...props }) => (
    <a
      {...props}
      target="_blank"
      rel="noopener noreferrer"
      className="text-blue-700 underline"
    >
      {children}
    </a>
  ),
  blockquote: ({ children }) => (
    <blockquote className="border-l-2 border-[#bdbdbd] pl-3 text-[#444]">
      {children}
    </blockquote>
  ),
  h1: ({ children }) => (
    <h1 className="text-lg font-bold">{children}</h1>
  ),
  h2: ({ children }) => (
    <h2 className="text-base font-bold">{children}</h2>
  ),
  h3: ({ children }) => (
    <h3 className="text-sm font-semibold">{children}</h3>
  ),
  h4: ({ children }) => (
    <h4 className="text-sm font-semibold">{children}</h4>
  ),
  h5: ({ children }) => (
    <h5 className="text-sm font-semibold">{children}</h5>
  ),
  h6: ({ children }) => (
    <h6 className="text-sm font-semibold">{children}</h6>
  ),
  hr: () => <hr className="border-[#d5d5d5]" />,
  ol: ({ children }) => (
    <ol className="list-decimal space-y-1 pl-6">{children}</ol>
  ),
  ul: ({ children }) => (
    <ul className="list-disc space-y-1 pl-6">{children}</ul>
  ),
  p: ({ children }) => <p className="whitespace-pre-wrap">{children}</p>,
  pre: ({ children }) => (
    <pre className="overflow-x-auto rounded-sm bg-[#f3f3f3] p-3 font-mono text-[12px] leading-[1.5]">
      {children}
    </pre>
  ),
  code: ({ children }) => (
    <code className="rounded-sm bg-[#f1f1f1] px-1 py-0.5 font-mono text-[12px]">
      {children}
    </code>
  ),
  table: ({ children }) => (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left">{children}</table>
    </div>
  ),
  th: ({ children }) => (
    <th className="border border-[#ccc] bg-[#f2f2f2] px-2 py-1 font-semibold">
      {children}
    </th>
  ),
  td: ({ children }) => (
    <td className="border border-[#ccc] px-2 py-1 align-top">{children}</td>
  ),
};

export function MarkdownText({
  text,
}: Readonly<MarkdownTextProps>): React.JSX.Element {
  return (
    <div className="space-y-3 break-words text-[13px] leading-[1.55] text-[#111]">
      <Markdown remarkPlugins={[remarkGfm]} components={COMPONENTS}>
        {text}
      </Markdown>
    </div>
  );
}
