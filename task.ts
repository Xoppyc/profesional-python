interface GridPoint {
  x: number;
  y: number;
  char: string;
}

function decodeHTMLEntities(text: string): string {
  return text
    .replace(/&nbsp;/gi, " ")
    .replace(/&amp;/gi, "&")
    .replace(/&lt;/gi, "<")
    .replace(/&gt;/gi, ">")
    .replace(/&quot;/gi, '"')
    .replace(/&#39;/gi, "'")
    .replace(/&#(\d+);/g, (_, code) => String.fromCharCode(Number(code)))
    .replace(/&#x([0-9a-f]+);/gi, (_, hex) =>
      String.fromCharCode(parseInt(hex, 16)),
    );
}

function stripMarkup(html: string): string {
  return decodeHTMLEntities(html.replace(/<[^>]*>/g, "")).trim();
}

function parseGridPointsFromHTML(html: string): GridPoint[] {
  const points: GridPoint[] = [];
  const rowRegex = /<tr[^>]*>([\s\S]*?)<\/tr>/gi;
  const cellRegex = /<t[dh][^>]*>([\s\S]*?)<\/t[dh]>/gi;

  let rowMatch: RegExpExecArray | null;
  while ((rowMatch = rowRegex.exec(html)) !== null) {
    const cells: string[] = [];
    let cellMatch: RegExpExecArray | null;

    while ((cellMatch = cellRegex.exec(rowMatch[1])) !== null) {
      cells.push(stripMarkup(cellMatch[1]));
    }

    if (cells.length >= 3) {
      const x = Number(cells[0]);
      const y = Number(cells[2]);
      const char = cells[1];

      if (
        Number.isInteger(x) &&
        Number.isInteger(y) &&
        x >= 0 &&
        y >= 0 &&
        char
      ) {
        points.push({ x, y, char });
      }
    }
  }
  return points;
}

function buildGrid(points: GridPoint[]): string[][] {
  if (points.length === 0) return [];

  let maxX = 0;
  let maxY = 0;

  for (const point of points) {
    if (point.x > maxX) maxX = point.x;
    if (point.y > maxY) maxY = point.y;
  }
  const grid: string[][] = Array.from({ length: maxY + 1 }, () =>
    Array.from({ length: maxX + 1 }, () => " "),
  );

  for (const point of points) {
    grid[point.y][point.x] = point.char;
  }

  return grid;
}

async function printGrid(): Promise<void> {
  const response = await fetch(
    "https://docs.google.com/document/d/e/2PACX-1vSvM5gDlNvt7npYHhp_XfsJvuntUhq184By5xO_pA4b_gCWeXb6dM6ZxwN8rE6S4ghUsCj2VKR21oEP/pub",
  );
  if (!response.ok) {
    throw new Error(
      `Failed to fetch doc: ${response.status} - ${response.statusText}`,
    );
  }

  const html = await response.text();
  const points = parseGridPointsFromHTML(html);
  const grid = buildGrid(points);

  for (let y = 0; y < grid.length; y++) {
    console.log(grid[y].join(""));
  }
}

printGrid();
