/**
 * The emoji in front of a product's name: 🍅 Tomato, 🌻 Sunflower oil. One per product type, listed in
 * assets/products/emoji.json.
 *
 * A list there means "the first one this phone can draw". A phone older than an emoji shows an empty box instead,
 * so 🫘 (only on newer phones) falls back to 🍲, and "" shows no emoji at all. Each emoji is tried once, by drawing it
 * on a small canvas and looking for colour.
 *
 * The emoji is only added where a name is drawn on screen. Names that are spoken aloud, sent by SMS or used as
 * labels for screen readers stay plain.
 */
import LIST from "@/assets/products/emoji.json";

const TABLE = LIST as Record<string, string | string[]>;
const drawable = new Map<string, boolean>();

function canDraw(emoji: string): boolean {
  const known = drawable.get(emoji);
  if (known !== undefined) return known;
  let ok = false;
  try {
    const c = document.createElement("canvas");
    c.width = c.height = 20;
    const g = c.getContext("2d", { willReadFrequently: true });
    if (g) {
      g.textBaseline = "top";
      g.font = "16px sans-serif";
      g.fillStyle = "#000";
      g.fillText(emoji, 0, 2);
      const px = g.getImageData(0, 0, 20, 20).data;
      // A colour emoji has coloured pixels; the empty box a phone draws for an unknown emoji is black or grey.
      for (let i = 0; i < px.length; i += 4) {
        if (px[i + 3] > 40 && Math.max(Math.abs(px[i] - px[i + 1]), Math.abs(px[i + 1] - px[i + 2])) > 24) {
          ok = true;
          break;
        }
      }
    }
  } catch {
    ok = false;
  }
  drawable.set(emoji, ok);
  return ok;
}

/** The emoji for a product type that this phone can draw, or "" when there is none. */
export function emojiFor(type?: string | null): string {
  const v = type ? TABLE[type] : undefined;
  if (!v) return "";
  if (typeof v === "string") return v;
  for (const e of v) if (!e || canDraw(e)) return e;
  return "";
}

/** "🍅 Tomato", for places that only take plain text (the options of a drop-down list). */
export function withEmoji(name: string, type?: string | null): string {
  const e = emojiFor(type);
  return e ? `${e} ${name}` : name;
}
