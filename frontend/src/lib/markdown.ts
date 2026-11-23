// Lightweight markdown -> HTML for trusted, short article content.
// Supports: # h1, ## h2, ### h3, - / * lists, 1. ordered lists, **bold**,
// _italic_, [text](url) links, > blockquotes, and ![alt](url|pending:key) figures.

function esc(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function escAttr(s: string): string {
  return esc(s).replace(/"/g, "&quot;");
}

function inline(s: string): string {
  const linked = esc(s).replace(
    /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
    (_match, label: string, url: string) =>
      `<a href="${url.replace(/"/g, "&quot;")}" target="_blank" rel="noopener noreferrer" class="font-medium text-brand-600 underline decoration-brand-200 underline-offset-2 hover:text-brand-700">${label}</a>`,
  );
  return linked
    .replace(/\*\*(.+?)\*\*/g, '<strong class="font-semibold">$1</strong>')
    .replace(/_([^_]+)_/g, "<em>$1</em>");
}

function isSafeMediaUrl(url: string): boolean {
  if (url.startsWith("/media/")) return true;
  if (/^https?:\/\//i.test(url)) {
    try {
      const u = new URL(url);
      return u.protocol === "http:" || u.protocol === "https:";
    } catch {
      return false;
    }
  }
  return false;
}

function isTableRow(line: string): boolean {
  return line.startsWith("|") && line.endsWith("|") && line.length > 2;
}

function splitCells(line: string): string[] {
  let text = line.trim();
  if (text.startsWith("|")) text = text.slice(1);
  if (text.endsWith("|")) text = text.slice(0, -1);
  return text.split("|").map((cell) => cell.trim());
}

function isTableSeparator(line: string): boolean {
  const cells = splitCells(line);
  return cells.length > 0 && cells.every((cell) => /^:?-{3,}:?$/.test(cell.replace(/\s/g, "")));
}

function renderTable(rows: string[]): string {
  const hasHeader = rows.length > 1 && isTableSeparator(rows[1]);
  const header = hasHeader ? splitCells(rows[0]) : [];
  const bodyRows = (hasHeader ? rows.slice(2) : rows).filter((row) => !isTableSeparator(row));
  const head = header
    .map(
      (cell) =>
        `<th class="border-b border-slate-200 bg-slate-50 px-3 py-2 text-left font-semibold text-slate-900">${inline(cell)}</th>`,
    )
    .join("");
  const body = bodyRows
    .map(
      (row) =>
        `<tr>${splitCells(row)
          .map((cell) => `<td class="border-b border-slate-100 px-3 py-2 align-top">${inline(cell)}</td>`)
          .join("")}</tr>`,
    )
    .join("");
  return (
    `<div class="my-4 overflow-x-auto">` +
    `<table class="w-full min-w-[20rem] border-collapse">` +
    (head ? `<thead><tr>${head}</tr></thead>` : "") +
    `<tbody>${body}</tbody></table></div>`
  );
}

function renderFigure(alt: string, url: string): string {
  const caption = esc(alt);
  const pending = /^pending:([a-z0-9][a-z0-9_-]*)$/i.exec(url.trim());
  if (pending) {
    const key = escAttr(pending[1]);
    return (
      `<figure class="my-4 overflow-hidden rounded-lg border border-dashed border-slate-300 bg-[#F8F9FA]" data-pending-image="${key}">` +
      `<div class="flex min-h-[180px] flex-col items-center justify-center gap-2 px-4 py-8 text-center">` +
      `<span class="text-xs font-medium uppercase tracking-wide text-slate-400">Ảnh minh họa</span>` +
      `<span class="max-w-sm text-sm font-medium text-slate-600">${caption}</span>` +
      `</div>` +
      `</figure>`
    );
  }
  if (!isSafeMediaUrl(url)) {
    return `<p class="my-2 leading-relaxed text-slate-600">${caption}</p>`;
  }
  const src = escAttr(url);
  return (
    `<figure class="my-4 overflow-hidden rounded-lg bg-[#F8F9FA]">` +
    `<img src="${src}" alt="${escAttr(alt)}" class="mx-auto h-auto w-full max-w-3xl object-contain" loading="lazy" decoding="async" />` +
    `</figure>`
  );
}

export function renderMarkdown(md: string): string {
  const lines = md.replace(/\r\n/g, "\n").split("\n");
  const html: string[] = [];
  let list: "ul" | "ol" | null = null;

  const closeList = () => {
    if (list) {
      html.push(`</${list}>`);
      list = null;
    }
  };

  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i].trim();
    if (!line) {
      closeList();
      continue;
    }

    if (line === "---" || line === "***") {
      closeList();
      html.push('<hr class="my-6 border-slate-200" />');
      continue;
    }

    if (isTableRow(line)) {
      closeList();
      const rows: string[] = [];
      while (i < lines.length && isTableRow(lines[i].trim())) {
        rows.push(lines[i].trim());
        i += 1;
      }
      i -= 1;
      html.push(renderTable(rows));
      continue;
    }

    const figure = /^!\[([^\]]*)\]\((.+)\)$/.exec(line);
    if (figure) {
      closeList();
      html.push(renderFigure(figure[1], figure[2].trim()));
      continue;
    }

    const h = /^(#{1,3})\s+(.*)$/.exec(line);
    if (h) {
      closeList();
      const level = h[1].length;
      const cls =
        level === 1
          ? "type-display mt-1 mb-3"
          : level === 2
            ? "type-title mt-5 mb-2"
            : "mt-4 mb-1.5 font-semibold";
      html.push(`<h${level} class="${cls}">${inline(h[2])}</h${level}>`);
      continue;
    }

    if (line.startsWith("> ")) {
      closeList();
      html.push(
        `<blockquote class="my-3 border-l-4 border-brand-200 bg-slate-50 px-3 py-2 text-sm leading-relaxed text-slate-600">${inline(line.slice(2))}</blockquote>`,
      );
      continue;
    }

    const ol = /^\d+\.\s+(.*)$/.exec(line);
    if (ol) {
      if (list !== "ol") {
        closeList();
        list = "ol";
        html.push('<ol class="my-2 list-decimal space-y-1 pl-5">');
      }
      html.push(`<li>${inline(ol[1])}</li>`);
      continue;
    }

    const ul = /^[-*]\s+(.*)$/.exec(line);
    if (ul) {
      if (list !== "ul") {
        closeList();
        list = "ul";
        html.push('<ul class="my-2 list-disc space-y-1 pl-5">');
      }
      html.push(`<li>${inline(ul[1])}</li>`);
      continue;
    }

    closeList();
    html.push(`<p class="my-2 leading-relaxed text-slate-600">${inline(line)}</p>`);
  }
  closeList();
  return html.join("");
}
