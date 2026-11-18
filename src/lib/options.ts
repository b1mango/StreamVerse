import type { PlatformId, QualityPreference } from "./types";

export const qualityOptionKeys: Array<{ value: QualityPreference; labelKey: string }> = [
  { value: "recommended", labelKey: "quality.recommended" },
  { value: "highest", labelKey: "quality.highest" },
  { value: "no_watermark", labelKey: "quality.no_watermark" },
  { value: "smallest", labelKey: "quality.smallest" }
];

export function getQualityOptions(translate: (key: string) => string) {
  return qualityOptionKeys.map((item) => ({
    value: item.value,
    label: translate(item.labelKey)
  }));
}

export const platformMeta: Record<PlatformId, { label: string; labelKey: string; code: string; color: string }> = {
  douyin: { label: "抖音", labelKey: "platform.douyin", code: "DY", color: "var(--douyin)" },
  bilibili: { label: "Bilibili", labelKey: "platform.bilibili", code: "BL", color: "var(--bilibili)" },
  youtube: { label: "YouTube", labelKey: "platform.youtube", code: "YT", color: "var(--youtube)" }
};

export function getPlatformLabel(platform: PlatformId, translate: (key: string) => string) {
  return translate(platformMeta[platform].labelKey);
}
