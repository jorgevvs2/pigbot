/** What the balloon next to Pigbot is doing. */
export interface Speech {
  visible: boolean;
  /** It asks if they want the notices, instead of saying a remark. Stays while it fades away. */
  asking: boolean;
  /** The last remark said. */
  phrase: number;
}

export const SILENT: Speech = { visible: false, asking: false, phrase: -1 };
export const ASKING = { visible: true, asking: true };

/** How long it stays as it is, in ms. */
export function timeOf({ visible, asking, phrase }: Speech): number {
  if (visible) return asking ? 8000 : 6000;
  return phrase < 0 && !asking ? 3200 : 12_000;
}

/** What comes when the time is over. The remarks take turns. */
export function afterTime(speech: Speech, remarks: number): Speech {
  if (speech.visible) return { ...speech, visible: false };
  if (!remarks) return speech;
  return { visible: true, asking: false, phrase: (speech.phrase + 1) % remarks };
}
