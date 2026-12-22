import type React from "react";

interface MarkdownTextProps {
  text: string;
}

const INLINE_PATTERN =
  /\\([\\\x60*_{}\[\]()#+\-.!>])|(\x60+)([\s\S]+?)\2|\[([^\]]+)\]\(([^)\s]+)(?:\s+["']([^"']*)["'])?\)|(\*\*|__|~~)([\s\S]+?)\7|(\*|_)([\s\S]+?)\9/g;

export function MarkdownText({ text }: Readonly<MarkdownTextProps>): React.JSX.Element {
  const lines = text.replace(/\r\n?/g, "\n").split("\n");

  return (
    <div className="space-y-3 break-words text-[13px] leading-[1.55] text-[#111]">
      {renderBlocks(lines, "markdown")}
    </div>
  );
}

function renderBlocks(lines: string[], prefix: string): React.ReactNode[] {
  const blocks: React.ReactNode[] = [];
  let index = 0;
  let blockIndex = 0;

  while (index < lines.length) {
    const line = lines[index];

    if (line.trim() === "") {
      index += 1;
      continue;
    }

    const key = prefix + "-" + blockIndex;
    blockIndex += 1;

    const fence = line.match(/^ {0,3}(\x60{3,}|~{3,})(.*)$/);
    if (fence) {
      const delimiter = fence[1].startsWith("~")
        ? "~"
        : String.fromCharCode(96);
      const closingFence = new RegExp(
        "^ {0,3}" + delimiter + "{" + fence[1].length + ",}\\s*$",
      );
      const codeLines: string[] = [];
      const language = fence[2].trim().split(/\s+/, 1)[0];

      index += 1;
      while (index < lines.length && !closingFence.test(lines[index])) {
        codeLines.push(lines[index]);
        index += 1;
      }
      if (index < lines.length) index += 1;

      blocks.push(
        <pre
          key={key}
          className="overflow-x-auto rounded-sm bg-[#f3f3f3] p-3 font-mono text-[12px] leading-[1.5]"
        >
          <code className={language ? "language-" + language : undefined}>
            {codeLines.join("\n")}
          </code>
        </pre>,
      );
      continue;
    }

    const heading = line.match(/^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$/);
    if (heading) {
      const content = renderInline(heading[2]);
      const className =
        heading[1].length === 1
          ? "text-lg font-bold"
          : heading[1].length === 2
            ? "text-base font-bold"
            : "text-sm font-semibold";
      const level = heading[1].length;

      if (level === 1) blocks.push(<h1 key={key} className={className}>{content}</h1>);
      else if (level === 2) blocks.push(<h2 key={key} className={className}>{content}</h2>);
      else if (level === 3) blocks.push(<h3 key={key} className={className}>{content}</h3>);
      else if (level === 4) blocks.push(<h4 key={key} className={className}>{content}</h4>);
      else if (level === 5) blocks.push(<h5 key={key} className={className}>{content}</h5>);
      else blocks.push(<h6 key={key} className={className}>{content}</h6>);

      index += 1;
      continue;
    }

    if (/^ {0,3}(?:(?:\*\s*){3,}|(?:-\s*){3,}|(?:_\s*){3,})$/.test(line)) {
      blocks.push(<hr key={key} className="border-[#d5d5d5]" />);
      index += 1;
      continue;
    }

    if (line.match(/^ {0,3}>/)) {
      const quoteLines: string[] = [];
      while (index < lines.length) {
        const quoteLine = lines[index].match(/^ {0,3}>\s?(.*)$/);
        if (!quoteLine) break;
        quoteLines.push(quoteLine[1]);
        index += 1;
      }
      blocks.push(
        <blockquote
          key={key}
          className="border-l-2 border-[#bdbdbd] pl-3 text-[#444]"
        >
          {renderBlocks(quoteLines, key + "-quote")}
        </blockquote>,
      );
      continue;
    }

    if (
      line.includes("|") &&
      index + 1 < lines.length &&
      isTableSeparator(lines[index + 1])
    ) {
      const headers = splitTableRow(line);
      index += 2;
      const rows: string[][] = [];

      while (index < lines.length && lines[index].includes("|") && lines[index].trim()) {
        rows.push(splitTableRow(lines[index]));
        index += 1;
      }

      blocks.push(
        <div key={key} className="overflow-x-auto">
          <table className="w-full border-collapse text-left">
            <thead>
              <tr>
                {headers.map((cell, cellIndex) => (
                  <th
                    key={key + "-header-" + cellIndex}
                    className="border border-[#ccc] bg-[#f2f2f2] px-2 py-1 font-semibold"
                  >
                    {renderInline(cell)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rowIndex) => (
                <tr key={key + "-row-" + rowIndex}>
                  {headers.map((_, cellIndex) => (
                    <td
                      key={key + "-cell-" + rowIndex + "-" + cellIndex}
                      className="border border-[#ccc] px-2 py-1 align-top"
                    >
                      {renderInline(row[cellIndex] ?? "")}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      );
      continue;
    }

    const listItem = line.match(/^ {0,3}([-+*]|\d+[.)])\s+(.*)$/);
    if (listItem) {
      const ordered = /^\d/.test(listItem[1]);
      const start = ordered ? Number.parseInt(listItem[1], 10) : undefined;
      const items: string[] = [];

      while (index < lines.length) {
        const current = lines[index].match(/^ {0,3}([-+*]|\d+[.)])\s+(.*)$/);
        if (!current || /^\d/.test(current[1]) !== ordered) break;
        items.push(current[2]);
        index += 1;
      }

      const children = items.map((item, itemIndex) => {
        const checkbox = item.match(/^\[([ xX])\]\s+(.*)$/);
        return (
          <li key={key + "-item-" + itemIndex}>
            {checkbox ? (
              <span className="mr-1.5 inline-flex items-center">
                <input
                  type="checkbox"
                  checked={checkbox[1].toLowerCase() === "x"}
                  disabled
                />
              </span>
            ) : null}
            {renderInline(checkbox ? checkbox[2] : item)}
          </li>
        );
      });

      blocks.push(
        ordered ? (
          <ol
            key={key}
            start={start}
            className="list-decimal space-y-1 pl-6"
          >
            {children}
          </ol>
        ) : (
          <ul key={key} className="list-disc space-y-1 pl-6">
            {children}
          </ul>
        ),
      );
      continue;
    }

    const paragraph: string[] = [];
    while (
      index < lines.length &&
      lines[index].trim() !== "" &&
      !isBlockStart(lines[index])
    ) {
      paragraph.push(lines[index]);
      index += 1;
    }

    if (paragraph.length === 0) {
      paragraph.push(lines[index]);
      index += 1;
    }

    blocks.push(
      <p key={key} className="whitespace-pre-wrap">
        {renderInline(paragraph.join("\n"))}
      </p>,
    );
  }

  return blocks;
}

function isBlockStart(line: string): boolean {
  return (
    /^ {0,3}(?:#{1,6}\s|>|[-+*]\s|\d+[.)]\s|\x60{3,}|~{3,})/.test(line) ||
    /^ {0,3}(?:(?:\*\s*){3,}|(?:-\s*){3,}|(?:_\s*){3,})$/.test(line)
  );
}

function isTableSeparator(line: string): boolean {
  return /^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(line);
}

function splitTableRow(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

function renderInline(text: string): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  let cursor = 0;
  let tokenIndex = 0;

  for (const match of text.matchAll(INLINE_PATTERN)) {
    const start = match.index ?? 0;
    const key = "inline-" + tokenIndex;
    tokenIndex += 1;

    if (start > cursor) nodes.push(text.slice(cursor, start));

    if (match[1] !== undefined) {
      nodes.push(match[1]);
    } else if (match[2] !== undefined) {
      nodes.push(
        <code
          key={key}
          className="rounded-sm bg-[#f1f1f1] px-1 py-0.5 font-mono text-[12px]"
        >
          {match[3]}
        </code>,
      );
    } else if (match[4] !== undefined && match[5] !== undefined) {
      const href = safeLink(match[5]);
      nodes.push(
        href ? (
          <a
            key={key}
            href={href}
            title={match[6]}
            target="_blank"
            rel="noopener noreferrer"
            className="text-blue-700 underline"
          >
            {renderInline(match[4])}
          </a>
        ) : (
          match[4]
        ),
      );
    } else if (match[7] !== undefined) {
      const content = renderInline(match[8]);
      nodes.push(
        match[7] === "~~" ? (
          <del key={key}>{content}</del>
        ) : (
          <strong key={key}>{content}</strong>
        ),
      );
    } else if (match[9] !== undefined) {
      nodes.push(<em key={key}>{renderInline(match[10])}</em>);
    }

    cursor = start + match[0].length;
  }

  if (cursor < text.length) nodes.push(text.slice(cursor));
  return nodes;
}

function safeLink(value: string): string | null {
  const href = value.trim();
  return /^(https?:\/\/|mailto:|\/(?!\/)|#)/i.test(href) ? href : null;
}
