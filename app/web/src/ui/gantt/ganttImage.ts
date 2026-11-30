// Gantt'ın PNG çıktısı (K-208, docs/12 "Gantt standardı"): ekranda görünen bölge ya da bütün Gantt (eksen, satır başlığı sütunları, kutular), üstte
// başlık satırı, altta açıklama şeridi ve notlar; beyaz zeminde. Tarayıcıda, ekran dışı tuvalde, kendi çizimimizden (Üretim akışı ile aynı yol;
// internetsiz, yazı tipleri sayfaya gömülü). Renkler ekrandakilerle aynıdır; soluk (odak dışı) kutular soluk çizilir. Üst sınır Üretim akışı
// görseliyle aynı: en çok 16.000 px kenar ve 100 milyon piksel alan; aşılırsa sınıra sığan satırlar (ve dönemler) çizilir.
import { iconColor } from "../../table/rules";
import { tokenColor } from "../palette";
import type { GanttSnapshot } from "./Gantt";
import { textOn } from "./ganttModel";

const MAX_SIDE = 16000;            // tarayıcıların tuval sınırının altında
const MAX_AREA = 100_000_000;
const SANS = '"Instrument Sans", "Segoe UI", sans-serif';
const NUM = 'Inter, "Segoe UI", sans-serif';
const PAD = 16;
const TITLE_H = 34;
const LEGEND_H = 26;

function rounded(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  const k = Math.min(r, w / 2, h / 2);
  ctx.beginPath();
  ctx.moveTo(x + k, y);
  ctx.arcTo(x + w, y, x + w, y + h, k);
  ctx.arcTo(x + w, y + h, x, y + h, k);
  ctx.arcTo(x, y + h, x, y, k);
  ctx.arcTo(x, y, x + w, y, k);
  ctx.closePath();
}

function clipText(ctx: CanvasRenderingContext2D, text: string, max: number): string {
  if (ctx.measureText(text).width <= max) return text;
  let s = text;
  while (s.length > 1 && ctx.measureText(`${s}…`).width > max) s = s.slice(0, -1);
  return s.length > 1 ? `${s}…` : "";
}

/** Görselin sınıra uydurulması: genişlik kenar sınırına kırpılır; yükseklik kenar ve alan sınırına sığan son satıra kadar. */
export function fitShot(input: GanttSnapshot, scale: number): { shot: GanttSnapshot; shown: number; total: number } {
  const legendLines = input.legend.length || input.notes.length ? 1 : 0;
  const extraH = TITLE_H + legendLines * LEGEND_H + 2 * PAD;
  const width = Math.min(input.width, MAX_SIDE / scale - 2 * PAD);
  const maxH = Math.min(MAX_SIDE / scale, MAX_AREA / (scale * scale * (width + 2 * PAD))) - extraH;
  const total = input.rows.length;
  if (input.height <= maxH && width === input.width) return { shot: input, shown: total, total };
  const rows = input.rows.filter((r) => r.y + r.h <= maxH);
  const height = Math.min(input.height, rows.length ? rows[rows.length - 1].y + rows[rows.length - 1].h : input.axisHeight);
  return { shot: { ...input, width, height, rows, heads: input.heads.filter((h) => h.x < width),
                   boxes: input.boxes.filter((b) => b.y + b.h <= height && b.x < width) }, shown: rows.length, total };
}

/** scale: çözünürlük (ekrandaki bölgede 2, bütün Gantt'ta 1,5). Dönüş: görsel ve sığan / toplam satır. */
export async function ganttPng(input: GanttSnapshot, title: string, scale = 2): Promise<{ blob: Blob; shown: number; total: number }> {
  await document.fonts?.ready;
  const { shot, shown, total } = fitShot(input, scale);
  const legendLines = shot.legend.length || shot.notes.length ? 1 : 0;
  const width = shot.width + 2 * PAD, height = TITLE_H + shot.height + legendLines * LEGEND_H + 2 * PAD;
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const ctx = canvas.getContext("2d")!;
  ctx.scale(scale, scale);
  const text = tokenColor("text"), muted = tokenColor("text-muted"), line = tokenColor("line");
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, width, height);
  ctx.fillStyle = text;
  ctx.font = `600 15px ${SANS}`;
  ctx.textBaseline = "middle";
  ctx.fillText(title, PAD, PAD + TITLE_H / 2 - 4);

  const ox = PAD, oy = PAD + TITLE_H;
  ctx.save();
  ctx.beginPath();
  ctx.rect(ox, oy, shot.width, shot.height);
  ctx.clip();
  // satırlar: zemin ve çizgi
  for (const r of shot.rows) {
    ctx.strokeStyle = line;
    ctx.beginPath();
    ctx.moveTo(ox, oy + r.y + r.h - 0.5);
    ctx.lineTo(ox + shot.width, oy + r.y + r.h - 0.5);
    ctx.stroke();
  }
  // kutular
  for (const b of shot.boxes) {
    const x = ox + b.x, y = oy + b.y;
    if (b.x < shot.header) continue;
    ctx.globalAlpha = b.dim ? 0.3 : 1;
    if (b.fill) {
      ctx.fillStyle = tokenColor("lead-50");
      rounded(ctx, x, y, b.w, b.h, 4);
      ctx.fill();
      ctx.strokeStyle = line;
      ctx.stroke();
      ctx.fillStyle = b.color;
      if (b.fill.vertical) { const fh = b.h * b.fill.ratio; rounded(ctx, x, y + b.h - fh, b.w, fh, 4); } else rounded(ctx, x, y, b.w * b.fill.ratio, b.h, 4);
      ctx.fill();
    } else {
      ctx.fillStyle = b.color;
      rounded(ctx, x, y, b.w, b.h, 4);
      ctx.fill();
    }
    if (b.text && b.w > 22) {
      ctx.fillStyle = b.fill ? (b.fill.ratio >= 0.3 ? textOn(b.color) : text) : textOn(b.color);
      ctx.font = `500 12px ${NUM}`;
      ctx.fillText(clipText(ctx, b.text, b.w - 8), x + 4, y + (b.fill?.vertical ? 9 : b.h / 2));
    }
    ctx.globalAlpha = 1;
  }
  // satır başlığı (solda sabit)
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(ox, oy + shot.axisHeight, shot.header, shot.height);
  for (const r of shot.rows) {
    for (const c of r.cells) {
      ctx.fillStyle = text;
      ctx.font = `600 13px ${SANS}`;
      // ekrandaki gibi satırın üstünde (uzun satırda ortada değil)
      ctx.fillText(clipText(ctx, c.title, c.w - 16), ox + c.x + 10, oy + r.y + 15);
      if (c.sub) {
        ctx.fillStyle = muted;
        ctx.font = `400 11px ${SANS}`;
        ctx.fillText(clipText(ctx, c.sub, c.w - 16), ox + c.x + 10, oy + r.y + 31);
      }
    }
    ctx.strokeStyle = line;
    ctx.beginPath();
    ctx.moveTo(ox, oy + r.y + r.h - 0.5);
    ctx.lineTo(ox + shot.header, oy + r.y + r.h - 0.5);
    ctx.stroke();
  }
  ctx.strokeStyle = line;
  ctx.beginPath();
  ctx.moveTo(ox + shot.header - 0.5, oy);
  ctx.lineTo(ox + shot.header - 0.5, oy + shot.height);
  ctx.stroke();
  // eksen (tablo başlığı renginde)
  ctx.fillStyle = tokenColor("table-head-bg");
  ctx.fillRect(ox, oy, shot.width, shot.axisHeight);
  ctx.font = `600 12px ${NUM}`;
  for (const h of shot.heads) {
    ctx.fillStyle = tokenColor("table-head-text");
    ctx.textAlign = "center";
    ctx.fillText(clipText(ctx, h.label, h.w - 6), ox + h.x + h.w / 2, oy + shot.axisHeight / 2);
    ctx.textAlign = "left";
    ctx.strokeStyle = tokenColor("table-head-border");
    ctx.beginPath();
    ctx.moveTo(ox + h.x + h.w - 0.5, oy);
    ctx.lineTo(ox + h.x + h.w - 0.5, oy + shot.axisHeight);
    ctx.stroke();
    if (h.today) { ctx.fillStyle = tokenColor("indigo-500"); ctx.fillRect(ox + h.x, oy + shot.axisHeight - 2, h.w, 2); }
  }
  ctx.fillStyle = tokenColor("table-head-bg");
  ctx.fillRect(ox, oy, shot.header, shot.axisHeight);
  ctx.font = `600 12px ${SANS}`;
  ctx.fillStyle = tokenColor("table-head-text");
  for (const c of shot.rowHeads) ctx.fillText(clipText(ctx, c.label, c.w - 16), ox + c.x + 10, oy + shot.axisHeight / 2);
  ctx.restore();
  ctx.strokeStyle = tokenColor("table-border");
  ctx.strokeRect(ox + 0.5, oy + 0.5, shot.width - 1, shot.height - 1);

  // açıklama şeridi ve notlar
  if (legendLines) {
    let x = PAD;
    const y = oy + shot.height + LEGEND_H / 2 + 4;
    ctx.font = `400 12px ${SANS}`;
    for (const item of shot.legend) {
      if (item.icon) {
        ctx.fillStyle = item.iconColor ?? iconColor({ icon: item.icon }) ?? text;
        ctx.beginPath();
        ctx.arc(x + 6, y, 4, 0, Math.PI * 2);
        ctx.fill();
      } else {
        ctx.fillStyle = item.color ?? line;
        rounded(ctx, x, y - 6, 12, 12, 3);
        ctx.fill();
      }
      ctx.fillStyle = muted;
      ctx.fillText(item.label, x + 18, y);
      x += 18 + ctx.measureText(item.label).width + 16;
    }
    ctx.fillStyle = text;
    for (const n of shot.notes) { ctx.fillText(n, x, y); x += ctx.measureText(n).width + 16; }
  }
  const blob = await new Promise<Blob>((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error("png"))), "image/png"));
  return { blob, shown, total };
}
