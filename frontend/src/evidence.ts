type Offset = { node: Text; index: number; end: number }
export type Rect = { x: number; y: number; width: number; height: number }
export type Mark = { page: number; quote: string; lines: Rect[]; frame?: Rect }

const ligatures: Record<string, string> = {
  'ﬀ': 'ff', 'ﬁ': 'fi', 'ﬂ': 'fl', 'ﬃ': 'ffi', 'ﬄ': 'ffl', 'ﬅ': 'st', 'ﬆ': 'st',
}

function units(text: string) {
  return Array.from(text, c => ligatures[c] ?? c).join('').replace(/\s+/gu, ' ')
}

function bounds(rects: Rect[]) {
  const x = Math.min(...rects.map(r => r.x))
  const y = Math.min(...rects.map(r => r.y))
  return { x, y, width: Math.max(...rects.map(r => r.x + r.width)) - x,
    height: Math.max(...rects.map(r => r.y + r.height)) - y }
}

export function mapEvidence(layer: HTMLElement, sheet: HTMLElement, page: number, quotes: string[]): Mark[] {
  const origin = sheet.getBoundingClientRect()
  if (!origin.width || !origin.height) return []
  const walker = document.createTreeWalker(layer, NodeFilter.SHOW_TEXT)
  const offsets: (Offset | undefined)[] = []
  let text = ''
  while (walker.nextNode()) {
    const node = walker.currentNode as Text
    if (!node.parentElement?.closest('span[role="presentation"]') || !node.data.trim()) continue
    // PDF.js emits a span for each text run. Leave a word boundary between runs.
    if (text && !text.endsWith(' ')) { text += ' '; offsets.push(undefined) }
    let index = 0
    for (const char of node.data) {
      const normalized = units(char)
      for (let i = 0; i < normalized.length; i++) {
        const letter = normalized[i]
        if (letter === ' ' && text.endsWith(' ')) continue
        text += letter
        offsets.push({ node, index, end: index + char.length })
      }
      index += char.length
    }
  }
  const marks: Mark[] = []
  for (const quote of new Set(quotes)) {
    const columns = quote.includes(' | ')
    const needle = units(columns ? quote.replace(/\s*\|\s*/g, ' ') : quote).trim()
    const start = text.indexOf(needle)
    if (needle.length < 8 || start < 0 || text.indexOf(needle, start + 1) >= 0) continue
    const before = text[start - 1] ?? ' '
    const after = text[start + needle.length] ?? ' '
    const word = /[\p{L}\p{N}]/u
    if ((word.test(needle[0]) && word.test(before)) || (word.test(needle.at(-1)!) && word.test(after))) continue
    const spans = new Map<Text, { start: number; end: number }>()
    for (const offset of offsets.slice(start, start + needle.length)) {
      if (!offset) continue
      const run = spans.get(offset.node)
      if (run) run.end = offset.end
      else spans.set(offset.node, { start: offset.index, end: offset.end })
    }
    const rectangles: Rect[] = []
    for (const [node, run] of spans) {
      const range = document.createRange()
      range.setStart(node, run.start)
      range.setEnd(node, run.end)
      for (const rect of range.getClientRects()) {
        if (rect.width <= 0 || rect.height <= 0) continue
        const x = (rect.left - origin.left) / origin.width
        const y = (rect.top - origin.top) / origin.height
        if (x < -.01 || y < -.01 || rect.right > origin.right + 3 || rect.bottom > origin.bottom + 3) continue
        rectangles.push({ x, y, width: rect.width / origin.width, height: rect.height / origin.height })
      }
    }
    if (!rectangles.length || rectangles.length < spans.size) continue
    if (columns && rectangles.some(rect => Math.abs(rect.y - rectangles[0].y) > rectangles[0].height * .35)) continue
    const lines: Rect[] = []
    for (const rect of rectangles) {
      const prev = lines.at(-1)
      const sameLine = prev && Math.abs(rect.y - prev.y) < Math.min(rect.height, prev.height) * .35
      if (sameLine && rect.x >= prev.x - .005 && rect.x <= prev.x + prev.width + .02) {
        lines[lines.length - 1] = bounds([prev, rect])
      } else lines.push(rect)
    }
    const paragraph = lines.length > 1 && lines.every((line, i) => i === 0 || (
      line.y > lines[i - 1].y && line.y - lines[i - 1].y <= Math.max(line.height, lines[i - 1].height) * 2
      && Math.min(line.x + line.width, lines[i - 1].x + lines[i - 1].width) > Math.max(line.x, lines[i - 1].x)
    ))
    marks.push({ page, quote, lines, frame: paragraph ? bounds(lines) : undefined })
  }
  return marks
}
