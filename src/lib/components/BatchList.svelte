<script lang="ts">
  import { createVirtualizer } from "@tanstack/svelte-virtual";
  import { Check, ListChecks } from "@lucide/svelte";
  import { untrack } from "svelte";
  import { t } from "../i18n";
  import { estimateFileSize, formatFileSize, visibleFormats } from "../media";
  import Thumb from "./Thumb.svelte";
  import Select from "./Select.svelte";
  import type { VideoAsset, VideoFormat } from "../types";

  let {
    items,
    selectedIds,
    selectedFormats,
    onToggle,
    onFormat
  }: {
    items: VideoAsset[];
    selectedIds: Set<string>;
    selectedFormats: Record<string, string>;
    onToggle: (id: string, index: number, shift: boolean) => void;
    onFormat: (id: string, formatId: string) => void;
  } = $props();

  let viewport = $state<HTMLDivElement | null>(null);
  const virtualizer = createVirtualizer<HTMLDivElement, HTMLDivElement>({
    count: 0,
    getScrollElement: () => viewport,
    estimateSize: () => 64,
    overscan: 8
  });

  function measureRow(node: HTMLDivElement) {
    $virtualizer.measureElement(node);
    const observer = typeof ResizeObserver !== "undefined"
      ? new ResizeObserver(() => $virtualizer.measureElement(node))
      : null;
    observer?.observe(node);
    return {
      destroy() {
        observer?.disconnect();
      }
    };
  }

  $effect(() => {
    const count = items.length;
    const scrollElement = viewport;
    untrack(() => {
      $virtualizer.setOptions({ count, getScrollElement: () => scrollElement });
    });
  });

  function formatOptionLabel(item: VideoAsset, format: VideoFormat) {
    const codec = format.codec && format.codec !== "自适应" ? format.codec : format.container;
    const size = format.fileSizeBytes && format.fileSizeBytes > 0
      ? formatFileSize(format.fileSizeBytes)
      : (() => {
          const estimate = estimateFileSize(format.bitrateKbps, item.durationSeconds);
          return estimate ? formatFileSize(estimate) : "--";
        })();
    return `${format.label} · ${codec} · ${size}`;
  }
</script>

{#snippet row(item: VideoAsset, index: number)}
  {@const formats = visibleFormats(item, "active")}
  {@const imageCount = item.imageUrls?.length ?? 0}
  <div class:selected={selectedIds.has(item.assetId)} class="batch-row" data-index={index}>
    <button
      class="check-button"
      class:checked={selectedIds.has(item.assetId)}
      type="button"
      aria-label={`${selectedIds.has(item.assetId) ? $t("common.deselect") : $t("common.select")} ${item.title}`}
      title={selectedIds.has(item.assetId) ? $t("common.deselect") : $t("common.select")}
      onclick={(event) => onToggle(item.assetId, index, event.shiftKey)}
    >
      {#if selectedIds.has(item.assetId)}<Check size={15} />{/if}
    </button>
    <Thumb url={item.coverUrl} platform={item.platform} title={item.title} iconSize={16} />
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="batch-copy" onclick={(event) => onToggle(item.assetId, index, event.shiftKey)}>
      <strong title={item.title}>{item.title}</strong>
      <span>{imageCount > 0 ? `${$t("content.album")} · ${imageCount} ${$t("content.images")}` : item.author || "Unknown"} · {item.publishDate || "--"}</span>
    </div>
    <Select
      ariaLabel={`${item.title} ${$t("batch.formatLabel")}`}
      value={selectedFormats[item.assetId] ?? formats.find((format) => format.recommended)?.id ?? formats[0]?.id ?? ""}
      disabled={item.formatStatus === "pending" || item.formatStatus === "failed"}
      options={imageCount > 0
        ? [{ value: "", label: `${$t("content.album")} · ${imageCount} ${$t("content.images")}` }]
        : formats.length > 0
          ? formats.map((format) => ({ value: format.id, label: formatOptionLabel(item, format) }))
          : [{ value: "", label: item.formatStatus === "pending" ? $t("batch.loadingFormats") : item.formatStatus === "failed" ? $t("batch.formatLoadFailed") : $t("common.auto") }]}
      onChange={(next) => {
        if (next) onFormat(item.assetId, next);
      }}
    />
  </div>
{/snippet}

{#if items.length === 0}
  <div class="empty-list"><ListChecks size={22} /><span>{$t("batch.empty")}</span></div>
{:else if items.length > 50}
  <div class="batch-viewport" bind:this={viewport}>
    <div class="virtual-space" style:height={`${$virtualizer.getTotalSize()}px`}>
      {#each $virtualizer.getVirtualItems() as virtualRow (virtualRow.key)}
        <div
          use:measureRow
          class="virtual-row"
          style:transform={`translateY(${virtualRow.start}px)`}
          data-index={virtualRow.index}
        >
          {@render row(items[virtualRow.index], virtualRow.index)}
        </div>
      {/each}
    </div>
  </div>
{:else}
  <div class="batch-static">
    {#each items as item, index (item.assetId)}{@render row(item, index)}{/each}
  </div>
{/if}
