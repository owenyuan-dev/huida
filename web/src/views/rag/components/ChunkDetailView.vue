<template>
  <div class="chunk-detail-view space-y-3">
    <n-descriptions v-if="showScores" bordered :column="2" size="small">
      <n-descriptions-item label="文档名称" :span="2">{{ filename }}</n-descriptions-item>
      <n-descriptions-item label="页码">第 {{ pageNo }} 页</n-descriptions-item>
      <n-descriptions-item label="章节路径">{{ headingPath || '正文' }}</n-descriptions-item>
      <n-descriptions-item label="Dense 向量">
        {{ denseScore != null ? `#${denseRank ?? '-'} (${denseScore.toFixed(4)})` : '未命中' }}
      </n-descriptions-item>
      <n-descriptions-item label="BM25 稀疏">
        {{ bm25Score != null ? `#${bm25Rank ?? '-'} (${bm25Score.toFixed(4)})` : '未命中' }}
      </n-descriptions-item>
      <n-descriptions-item label="RRF 融合分">
        {{ rrfScore != null ? rrfScore.toFixed(5) : '-' }}
      </n-descriptions-item>
      <n-descriptions-item label="Rerank 精排分">
        <n-tag size="tiny" :type="rerankScore != null ? 'success' : 'default'">
          {{ rerankScore != null ? rerankScore.toFixed(4) : '未启用' }}
        </n-tag>
      </n-descriptions-item>
    </n-descriptions>

    <div v-if="contextualPrefix" class="prefix-box">
      <b>上下文摘要前缀：</b>{{ contextualPrefix }}
    </div>

    <div>
      <div class="flex items-center justify-between mb-1">
        <span class="text-xs font-semibold" :style="{ color: themeVars.infoColor }">
          命中子块片段（精确召回）
        </span>
        <n-button size="tiny" quaternary @click="copyText(snippet)">复制片段</n-button>
      </div>
      <div
        class="snippet-box"
        :style="{
          background: isDark ? 'rgba(59, 130, 246, 0.12)' : '#eff6ff',
          borderLeftColor: themeVars.primaryColor,
          color: themeVars.textColor1,
        }"
      >
        {{ snippet }}
      </div>
    </div>

    <template v-if="parentContent">
      <n-collapse v-if="collapseParent">
        <n-collapse-item title="查看所属完整父块原文" name="parent">
          <div
            class="parent-box"
            :style="{
              background: isDark ? 'rgba(255, 255, 255, 0.04)' : '#f9fafb',
              borderColor: themeVars.borderColor,
              color: themeVars.textColor2,
            }"
          >
            {{ parentContent }}
          </div>
        </n-collapse-item>
      </n-collapse>
      <div v-else>
        <div class="flex items-center justify-between mb-1">
          <span class="text-xs font-semibold" :style="{ color: themeVars.textColor2 }">
            回溯父块原文（送入 LLM 上下文）
          </span>
          <n-button size="tiny" quaternary @click="copyText(parentContent)">复制父块</n-button>
        </div>
        <div
          class="parent-box"
          :style="{
            background: isDark ? 'rgba(255, 255, 255, 0.04)' : '#f9fafb',
            borderColor: themeVars.borderColor,
            color: themeVars.textColor2,
          }"
        >
          {{ parentContent }}
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue';
  import { useMessage, useThemeVars } from 'naive-ui';
  import { useDesignSettingStore } from '@/store/modules/designSetting';

  withDefaults(
    defineProps<{
      filename: string;
      pageNo: number;
      headingPath?: string;
      snippet: string;
      parentContent?: string;
      contextualPrefix?: string;
      denseRank?: number | null;
      denseScore?: number | null;
      bm25Rank?: number | null;
      bm25Score?: number | null;
      rrfScore?: number | null;
      rerankScore?: number | null;
      showScores?: boolean;
      collapseParent?: boolean;
    }>(),
    {
      headingPath: '',
      parentContent: '',
      contextualPrefix: '',
      denseRank: null,
      denseScore: null,
      bm25Rank: null,
      bm25Score: null,
      rrfScore: null,
      rerankScore: null,
      showScores: true,
      collapseParent: false,
    }
  );

  const message = useMessage();
  const themeVars = useThemeVars();
  const designStore = useDesignSettingStore();
  const isDark = computed(() => designStore.darkTheme);

  async function copyText(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      message.success('已复制到剪贴板');
    } catch {
      message.warning('当前环境不支持剪贴板写入');
    }
  }
</script>

<style scoped>
  .prefix-box {
    font-size: 12px;
    padding: 8px 10px;
    border-radius: 6px;
    background: rgba(245, 158, 11, 0.12);
    color: #b45309;
  }

  .snippet-box {
    border-left: 3px solid #2563eb;
    padding: 10px 12px;
    border-radius: 4px;
    font-size: 13px;
    white-space: pre-wrap;
    word-break: break-word;
    line-height: 1.6;
  }

  .parent-box {
    border: 1px solid #e5e7eb;
    padding: 10px 12px;
    border-radius: 4px;
    font-size: 12.5px;
    white-space: pre-wrap;
    word-break: break-word;
    line-height: 1.6;
    max-height: 260px;
    overflow-y: auto;
  }
</style>
