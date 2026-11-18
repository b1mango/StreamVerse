import type { LanguageCode, PlatformId } from "./types";

export type WorkflowMode = "single" | "profile" | "playlist";

export interface InputTarget {
  platform: PlatformId;
  mode: WorkflowMode | "unknown";
}

export interface ResolvedInputRoute {
  platform: PlatformId;
  mode: WorkflowMode;
  switched: boolean;
}

const PLATFORM_LABELS: Record<LanguageCode, Record<PlatformId, string>> = {
  "zh-CN": {
    douyin: "抖音",
    bilibili: "Bilibili",
    youtube: "YouTube"
  },
  en: {
    douyin: "Douyin",
    bilibili: "Bilibili",
    youtube: "YouTube"
  }
};

function modeLabel(
  platform: PlatformId,
  mode: Exclude<InputTarget["mode"], "unknown">,
  language: LanguageCode
) {
  if (language === "en") {
    if (mode === "single") return "Single Video";
    if (mode === "playlist") return "Playlist";
    return platform === "youtube" ? "Channel" : "Profile Batch";
  }
  if (mode === "single") return "单视频";
  if (mode === "playlist") return "合集";
  return platform === "youtube" ? "主页频道" : "主页批量";
}

function normalizedInput(value: string) {
  return value.trim().toLowerCase();
}

function isAmbiguousDouyinShortLink(value: string, platform: PlatformId) {
  return platform === "douyin" && (/v\.douyin\.com\//i.test(value) || /iesdouyin\.com\/share\//i.test(value));
}

export function detectInputTarget(value: string): InputTarget | null {
  const input = normalizedInput(value);
  if (!input) return null;

  if (/\b(bv[0-9a-z]{10,})\b/i.test(value) || input.includes("bilibili.com") || input.includes("b23.tv")) {
    const mode = input.includes("space.bilibili.com")
      ? "profile"
      : input.includes("b23.tv") || /\/(?:video|bangumi\/play)(?:\/|\?|$)/.test(input) || /\bbv[0-9a-z]{10,}\b/i.test(value)
        ? "single"
        : "unknown";
    return {
      platform: "bilibili",
      mode
    };
  }

  if (input.includes("douyin.com") || input.includes("iesdouyin.com")) {
    // 抖音单视频只接受分享文案中的短链；网页地址仅支持创作者主页（/user/）
    const mode = /\/user(?:\/|\?|$)/.test(input) ? "profile" : "unknown";
    return { platform: "douyin", mode };
  }

  if (input.includes("youtube.com") || input.includes("youtu.be")) {
    const mode = input.includes("youtu.be/") || /\/(?:watch|shorts|live)(?:\/|\?|$)/.test(input)
      ? "single"
      : /youtube\.com\/playlist\?[^#]*\blist=/.test(input)
        ? "playlist"
        : /youtube\.com\/(?:@[^/?#]+|channel\/[^/?#]+|c\/[^/?#]+|user\/[^/?#]+)(?:\/(?:featured|videos|shorts|streams))?(?:[/?#]|$)/.test(input)
        ? "profile"
        : "unknown";
    return { platform: "youtube", mode };
  }

  return null;
}

/**
 * Resolves a pasted link to its canonical (platform, mode) workspace when valid,
 * allowing the UI to auto-switch tabs instead of blocking the user with an error.
 */
export function resolveInputRoute(
  value: string,
  currentPlatform: PlatformId,
  currentMode: WorkflowMode
): ResolvedInputRoute | null {
  const target = detectInputTarget(value);
  if (!target) return null;

  let nextMode: WorkflowMode;
  if (target.mode !== "unknown") {
    nextMode = target.mode;
  } else if (isAmbiguousDouyinShortLink(value, target.platform)) {
    nextMode = currentMode === "profile" ? "profile" : "single";
  } else {
    return null;
  }

  if (validateInputTarget(value, target.platform, nextMode) !== null) {
    return null;
  }

  return {
    platform: target.platform,
    mode: nextMode,
    switched: target.platform !== currentPlatform || nextMode !== currentMode
  };
}

export function validateInputTarget(
  value: string,
  selectedPlatform: PlatformId,
  selectedMode: WorkflowMode,
  language: LanguageCode = "zh-CN"
): string | null {
  const labels = PLATFORM_LABELS[language] ?? PLATFORM_LABELS["zh-CN"];
  const target = detectInputTarget(value);
  if (!target) {
    return language === "en"
      ? "No supported video, profile, or playlist URL detected. Please check the link."
      : "未识别到受支持的作品或主页链接，请检查链接是否完整。";
  }

  if (target.platform !== selectedPlatform) {
    const detectedMode = target.mode === "unknown" ? "" : modeLabel(target.platform, target.mode, language);
    return language === "en"
      ? `Detected a ${labels[target.platform]}${detectedMode ? ` ${detectedMode}` : ""} link. Switch to that module to analyze.`
      : `检测到这是${labels[target.platform]}${detectedMode}链接，请切换到对应模块后再解析。`;
  }

  if (target.mode === "unknown") {
    if (!isAmbiguousDouyinShortLink(value, target.platform)) {
      if (target.platform === "douyin") {
        return language === "en"
          ? "For Douyin single videos, paste the full share text containing a v.douyin.com short link; for profiles, use https://www.douyin.com/user/… or a profile share link."
          : "抖音单视频请粘贴完整分享文案（含 v.douyin.com 短链）；解析主页可用 https://www.douyin.com/user/… 地址或主页分享文案。";
      }
      return language === "en"
        ? `This ${labels[target.platform]} link is not a supported video or creator profile URL. Copy a specific video or profile address.`
        : `这是${labels[target.platform]}链接，但不是当前支持的作品或主页链接，请复制具体作品页或创作者主页地址。`;
    }
  }

  if (target.mode !== "unknown" && target.mode !== selectedMode) {
    const detectedMode = modeLabel(target.platform, target.mode, language);
    return language === "en"
      ? `Detected a ${labels[target.platform]} ${detectedMode} link. Switch to ${labels[target.platform]} ${detectedMode}.`
      : `检测到这是${labels[target.platform]}${detectedMode}链接，请切换到${labels[target.platform]}${detectedMode}模块。`;
  }

  return null;
}
