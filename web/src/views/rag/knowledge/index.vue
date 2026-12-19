<template>
  <div class="space-y-4">
    <!-- 知识库管理与新建 -->
    <n-card title="企业知识库列表" size="small" :bordered="false">
      <template #header-extra>
        <div class="flex items-center gap-2">
          <n-button size="small" @click="() => refreshAll()">刷新</n-button>
          <n-button size="small" type="primary" @click="showCreateModal = true">新建知识库</n-button>
        </div>
      </template>

      <div class="flex flex-wrap gap-3">
        <div
          v-for="kb in kbs"
          :key="kb.id"
          class="kb-card"
          :class="{ 'is-active': selectedKbId === kb.id }"
          @click="selectKb(kb.id)"
        >
          <div class="flex items-center justify-between gap-2">
            <span class="font-semibold text-sm">{{ kb.name }}</span>
            <n-tag size="tiny" type="info">{{ kb.department_code }}</n-tag>
          </div>
          <p class="text-xs text-gray-500 mt-1 truncate">{{ kb.description || '无描述' }}</p>
          <div class="text-xs text-gray-400 mt-2">
            文档：<b>{{ kb.doc_count }}</b> ｜ 切片：<b>{{ kb.chunk_count }}</b>
          </div>
        </div>
      </div>
    </n-card>

    <!-- 文档上传与解析入库配置 -->
    <n-card title="上传文档并执行离线解析索引" size="small" :bordered="false">
      <div class="grid grid-cols-1 md:grid-cols-6 gap-3 mb-3">
        <div>
          <div class="text-xs text-gray-500 mb-1">目标知识库</div>
          <n-select v-model:value="uploadKbId" size="small" :options="kbSelectOptions" />
        </div>
        <div>
          <div class="text-xs text-gray-500 mb-1">文档密级（ACL 前置过滤）</div>
          <n-select v-model:value="securityLevel" size="small" :options="securityLevelOptions" />
        </div>
        <div>
          <div class="text-xs text-gray-500 mb-1">文档解析引擎（实验对比维度 ①）</div>
          <n-select v-model:value="parseEngine" size="small" :options="parseEngineOptions" />
        </div>
        <div>
          <div class="text-xs text-gray-500 mb-1">文本分块策略（实验对比维度 ②）</div>
          <n-select v-model:value="chunkStrategy" size="small" :options="chunkStrategyOptions" />
        </div>
        <div>
          <div class="text-xs text-gray-500 mb-1">重复文档策略</div>
          <n-select v-model:value="dedupStrategy" size="small" :options="dedupOptions" />
        </div>
        <div>
          <div class="text-xs text-gray-500 mb-1">最大解析页数 / 异步模式</div>
          <div class="flex items-center gap-2">
            <n-input-number
              v-model:value="maxPages"
              size="small"
              clearable
              :min="1"
              :max="500"
              placeholder="全量"
              style="flex: 1"
            />
            <n-checkbox v-model:checked="asyncMode" size="small">后台异步</n-checkbox>
          </div>
        </div>
      </div>

      <n-upload
        multiple
        :custom-request="handleCustomUpload"
        :show-file-list="false"
        accept=".pdf,.docx,.xlsx,.md,.txt"
      >
        <n-upload-dragger>
          <div class="py-3">
            <p class="text-sm font-medium">点击或拖拽多个 PDF / Word(.docx) / Excel(.xlsx) / Markdown / TXT 文件到此处上传入库</p>
            <p class="text-xs text-gray-400 mt-1">
              系统将自动执行：解析（含跨页续表表头继承）→ 多粒度分块 → 1024维向量化 → ParadeDB 稠密/中文BM25 双索引事务落库
            </p>
          </div>
        </n-upload-dragger>
      </n-upload>
      <div v-if="activeUploads > 0" class="mt-2 flex items-center gap-2 text-xs text-blue-600">
        <n-spin size="small" />
        <span>正在上传/处理 {{ activeUploads }} 个文档，请稍候...</span>
      </div>
    </n-card>

    <!-- 文档列表 -->
    <n-card size="small" :bordered="false">
      <template #header>
        <div class="flex items-center gap-2">
          <span>已入库文档列表</span>
          <n-tag v-if="selectedKbId" size="small" type="info" closable @close="selectKb(selectedKbId)">
            当前筛选：KB #{{ selectedKbId }}
          </n-tag>
        </div>
      </template>
      <template #header-extra>
        <n-input
          v-model:value="docSearch"
          size="small"
          clearable
          placeholder="按文件名搜索文档..."
          style="width: 220px"
        />
      </template>
      <n-data-table
        :columns="columns"
        :data="filteredDocuments"
        :loading="loadingDocs"
        :scroll-x="1100"
        :pagination="{ pageSize: 12 }"
        :bordered="false"
      />
    </n-card>

    <!-- 新建知识库弹窗 -->
    <n-modal v-model:show="showCreateModal" preset="dialog" title="新建企业知识库">
      <n-form label-placement="top" class="mt-3">
        <n-form-item label="知识库名称" required>
          <n-input v-model:value="newKb.name" placeholder="例如：研发部技术规范库" />
        </n-form-item>
        <n-form-item label="归属部门编码（预留 Phase 2 RBAC 权限过滤）">
          <n-input v-model:value="newKb.department_code" placeholder="例如：rd_dept / hr_dept / default" />
        </n-form-item>
        <n-form-item label="知识库描述">
          <n-input v-model:value="newKb.description" type="textarea" placeholder="说明该知识库包含的业务文档范围" />
        </n-form-item>
      </n-form>
      <template #action>
        <n-button @click="showCreateModal = false">取消</n-button>
        <n-button type="primary" :loading="creatingKb" @click="handleCreateKb">确定创建</n-button>
      </template>
    </n-modal>

    <!-- 解析结果与父子切片对照抽屉 -->
    <n-drawer v-model:show="showChunkDrawer" width="760">
      <n-drawer-content :title="drawerData ? `文档切片预览：${drawerData.document.filename}` : '切片预览'">
        <n-spin :show="loadingChunks">
          <n-tabs v-if="drawerData" type="line">
            <n-tab-pane name="chunks" :tab="`父子切片明细 (${drawerData.chunks.length})`">
              <div class="flex items-center justify-between gap-2 mb-3">
                <n-input
                  v-model:value="chunkSearch"
                  size="small"
                  clearable
                  placeholder="筛选切片内容或章节路径..."
                  style="max-width: 320px"
                />
                <span class="text-xs text-gray-400">
                  匹配 {{ filteredChunks.length }} 条（每页 {{ chunkPageSize }} 条）
                </span>
              </div>
              <div class="space-y-3">
                <n-card
                  v-for="chunk in pagedChunks"
                  :key="chunk.id"
                  size="small"
                  embedded
                >
                  <div class="flex flex-wrap items-center justify-between gap-2 mb-2">
                    <div class="flex items-center gap-2">
                      <n-tag size="tiny" type="primary">#{{ chunk.chunk_index + 1 }}</n-tag>
                      <n-tag size="tiny" type="info">第 {{ chunk.page_no }} 页</n-tag>
                      <span class="text-xs text-gray-500">{{ chunk.heading_path || '无标题路径' }}</span>
                    </div>
                    <span class="text-xs text-gray-400">Parent #{{ chunk.parent_id }}</span>
                  </div>
                  <ChunkDetailView
                    :filename="drawerData.document.filename"
                    :page-no="chunk.page_no"
                    :heading-path="chunk.heading_path"
                    :snippet="chunk.content"
                    :parent-content="chunk.parent_content"
                    :contextual-prefix="chunk.contextual_prefix"
                    :show-scores="false"
                    :collapse-parent="true"
                  />
                </n-card>
              </div>
              <div v-if="filteredChunks.length > chunkPageSize" class="flex justify-end mt-3">
                <n-pagination v-model:page="chunkPage" :page-size="chunkPageSize" :item-count="filteredChunks.length" size="small" />
              </div>
            </n-tab-pane>
            <n-tab-pane name="markdown" tab="解析后 Markdown 原文">
              <pre class="markdown-raw">{{ drawerData.document.parsed_markdown || '暂无解析文本' }}</pre>
            </n-tab-pane>
          </n-tabs>
        </n-spin>
      </n-drawer-content>
    </n-drawer>
  </div>
</template>

<script setup lang="ts">
  import { computed, h, onActivated, onBeforeUnmount, onDeactivated, onMounted, reactive, ref, watch } from 'vue';
  import { NButton, NPopconfirm, NProgress, NSpace, NTag, NTooltip, useMessage, type DataTableColumns, type UploadCustomRequestOptions } from 'naive-ui';
  import ChunkDetailView from '../components/ChunkDetailView.vue';
  import {
    createKb,
    deleteDocument,
    getDocumentChunks,
    listDocuments,
    listKbs,
    retryDocument,
    uploadDocument,
    type ChunkStrategy,
    type DocumentChunksResponse,
    type DocumentItem,
    type KnowledgeBaseItem,
    type ParseEngine,
  } from '@/api/rag';

  const message = useMessage();

  const kbs = ref<KnowledgeBaseItem[]>([]);
  const selectedKbId = ref<number | null>(null);
  const uploadKbId = ref<number>(1);
  const securityLevel = ref<1 | 2 | 3>(1);
  const parseEngine = ref<ParseEngine>('smart_auto');
  const chunkStrategy = ref<ChunkStrategy>('parent_child');
  const dedupStrategy = ref<'skip' | 'replace' | 'allow'>('skip');
  const maxPages = ref<number | null>(null);
  const asyncMode = ref<boolean>(true);
  let pollTimer: number | null = null;
  let isPageActive = true;

  const documents = ref<DocumentItem[]>([]);
  const docSearch = ref('');
  const loadingDocs = ref(false);
  const retryingId = ref<number | null>(null);
  const activeUploads = ref(0);

  const showCreateModal = ref(false);
  const creatingKb = ref(false);
  const newKb = reactive({ name: '', description: '', department_code: 'default' });

  const showChunkDrawer = ref(false);
  const loadingChunks = ref(false);
  const drawerData = ref<DocumentChunksResponse | null>(null);
  const chunkSearch = ref('');
  const chunkPage = ref(1);
  const chunkPageSize = 30;

  watch(chunkSearch, () => {
    chunkPage.value = 1;
  });

  const filteredDocuments = computed(() => {
    const q = docSearch.value.trim().toLowerCase();
    if (!q) return documents.value;
    return documents.value.filter((d) => d.filename.toLowerCase().includes(q));
  });

  const filteredChunks = computed(() => {
    const list = drawerData.value?.chunks || [];
    const q = chunkSearch.value.trim().toLowerCase();
    if (!q) return list;
    return list.filter(
      (c) =>
        c.content.toLowerCase().includes(q) ||
        (c.heading_path || '').toLowerCase().includes(q) ||
        (c.contextual_prefix || '').toLowerCase().includes(q)
    );
  });

  const pagedChunks = computed(() => {
    const start = (chunkPage.value - 1) * chunkPageSize;
    return filteredChunks.value.slice(start, start + chunkPageSize);
  });

  const kbSelectOptions = computed(() =>
    kbs.value.map((kb) => ({ label: `${kb.name} (#${kb.id})`, value: kb.id }))
  );

  const securityLevelOptions = [
    { label: 'L1 公开（全员可检索）', value: 1 },
    { label: 'L2 内部（本部门员工可检索）', value: 2 },
    { label: 'L3 机密（主管/财务/管理员）', value: 3 },
  ];

  const parseEngineOptions = [
    { label: '按页智能路由 smart_auto（推荐 · 大PDF省80%费用）', value: 'smart_auto' },
    { label: 'PyMuPDF 纯文本提取（E0 基线）', value: 'pymupdf' },
    { label: '全量视觉 OCR 解析（复杂扫描件）', value: 'vision_ocr' },
  ];

  const chunkStrategyOptions = [
    { label: 'Markdown 结构化父子块（E2–E4 推荐）', value: 'parent_child' },
    { label: '递归字符分块（E0–E1 基线）', value: 'recursive' },
    { label: 'Contextual Retrieval 上下文增强（E5）', value: 'contextual' },
  ];

  const dedupOptions = [
    { label: 'SHA-256 一致时自动跳过', value: 'skip' },
    { label: '覆盖旧版本并重建索引', value: 'replace' },
    { label: '允许同内容多副本入库', value: 'allow' },
  ];

  const columns: DataTableColumns<DocumentItem> = [
    { title: 'ID', key: 'id', width: 64 },
    { title: '文件名', key: 'filename', ellipsis: { tooltip: true } },
    {
      title: '密级',
      key: 'security_level',
      width: 82,
      render: (row) => {
        const lvl = row.security_level ?? 1;
        const type = lvl >= 3 ? 'error' : lvl === 2 ? 'warning' : 'success';
        const label = lvl >= 3 ? 'L3 机密' : lvl === 2 ? 'L2 内部' : 'L1 公开';
        return h(NTag, { size: 'small', type }, () => label);
      },
    },
    {
      title: '页数/OCR页',
      key: 'page_count',
      width: 115,
      render: (row) => `${row.processed_pages || row.page_count}/${row.page_count} (OCR:${row.ocr_pages || 0})`,
    },
    { title: '切片数', key: 'chunk_count', width: 76 },
    {
      title: '解析引擎',
      key: 'parse_engine',
      width: 115,
      render: (row) =>
        h(
          NTag,
          { size: 'small', type: row.parse_engine === 'smart_auto' ? 'primary' : row.parse_engine === 'vision_ocr' ? 'success' : 'default' },
          () => row.parse_engine
        ),
    },
    {
      title: '分块策略',
      key: 'chunk_strategy',
      width: 120,
      render: (row) => h(NTag, { size: 'small', type: 'info' }, () => row.chunk_strategy),
    },
    {
      title: '状态与进度',
      key: 'status',
      width: 145,
      render: (row) => {
        if (row.status === 'processing') {
          const pct = row.page_count > 0 ? Math.min(90, Math.round(((row.processed_pages || 0) * 90) / row.page_count)) : 12;
          return h(NProgress, { type: 'line', percentage: pct, processing: true, indicatorPlacement: 'inside' });
        }
        if (row.status === 'indexing') {
          return h(NProgress, { type: 'line', percentage: 95, status: 'info', processing: true, indicatorPlacement: 'inside' });
        }
        if (row.status === 'failed') {
          return h(
            NTooltip,
            { trigger: 'hover' },
            {
              trigger: () => h(NTag, { size: 'small', type: 'error' }, () => '入库失败'),
              default: () => row.error_message || '未知错误',
            }
          );
        }
        return h(NTag, { size: 'small', type: 'success' }, () => '已完成');
      },
    },
    {
      title: '操作',
      key: 'actions',
      width: 230,
      render: (row) =>
        h(NSpace, { size: 'small' }, () => [
          h(
            NButton,
            { size: 'tiny', type: 'primary', secondary: true, onClick: () => openChunks(row.id) },
            () => '切片预览'
          ),
          row.status === 'failed'
            ? h(
                NButton,
                {
                  size: 'tiny',
                  type: 'warning',
                  secondary: true,
                  loading: retryingId.value === row.id,
                  onClick: () => handleRetry(row),
                },
                () => '重试解析'
              )
            : null,
          h(
            NPopconfirm,
            { onPositiveClick: () => handleDelete(row.id) },
            {
              trigger: () => h(NButton, { size: 'tiny', type: 'error', secondary: true }, () => '删除'),
              default: () => `确认删除文档《${row.filename}》及其全部向量索引？`,
            }
          ),
        ]),
    },
  ];

  async function refreshAll(silent = false) {
    if (!silent) loadingDocs.value = true;
    try {
      const [kbList, docList] = await Promise.all([
        listKbs(),
        listDocuments(selectedKbId.value ?? undefined),
      ]);
      if (!isPageActive) return;
      kbs.value = kbList;
      if (kbs.value.length && !kbs.value.some((k) => k.id === uploadKbId.value)) {
        uploadKbId.value = kbs.value[0].id;
      }
      documents.value = docList;
      schedulePollIfNeeded();
    } catch (err: any) {
      if (!silent) message.error(`加载知识库数据失败：${err?.message || err}`);
    } finally {
      if (!silent) loadingDocs.value = false;
    }
  }

  function clearPollTimer() {
    if (pollTimer) {
      window.clearTimeout(pollTimer);
      pollTimer = null;
    }
  }

  function schedulePollIfNeeded() {
    clearPollTimer();
    if (!isPageActive) return;
    const hasRunning = documents.value.some((d) => d.status === 'processing' || d.status === 'indexing');
    if (hasRunning) {
      pollTimer = window.setTimeout(() => {
        refreshAll(true);
      }, 2500);
    }
  }

  function selectKb(kbId: number) {
    selectedKbId.value = selectedKbId.value === kbId ? null : kbId;
    uploadKbId.value = kbId;
    refreshAll();
  }

  async function handleCreateKb() {
    if (!newKb.name.trim()) {
      message.warning('请输入知识库名称');
      return;
    }
    creatingKb.value = true;
    try {
      await createKb({
        name: newKb.name.trim(),
        description: newKb.description.trim(),
        department_code: newKb.department_code.trim() || 'default',
      });
      message.success('知识库创建成功');
      showCreateModal.value = false;
      newKb.name = '';
      newKb.description = '';
      newKb.department_code = 'default';
      await refreshAll();
    } catch (err: any) {
      message.error(err?.message || '创建失败');
    } finally {
      creatingKb.value = false;
    }
  }

  async function handleCustomUpload({ file, onFinish, onError }: UploadCustomRequestOptions) {
    if (!file.file) return;
    activeUploads.value += 1;
    try {
      const res = await uploadDocument({
        file: file.file,
        kb_id: uploadKbId.value,
        parse_engine: parseEngine.value,
        chunk_strategy: chunkStrategy.value,
        security_level: securityLevel.value,
        max_pages: maxPages.value,
        async_mode: asyncMode.value,
        dedup_strategy: dedupStrategy.value,
      });
      if (res.deduplicated) {
        message.info(res.message || `文档《${res.filename}》已存在相同内容，自动去重跳过`);
      } else if (res.async_mode) {
        message.info(`已提交后台流式解析：${res.filename}（可实时查看页级进度）`);
      } else {
        message.success(`入库完成：${res.filename}（${res.page_count}页 / ${res.child_count}切片）`);
      }
      onFinish();
      await refreshAll(true);
    } catch (err: any) {
      message.error(`上传入库失败：${err?.message || err}`);
      onError();
    } finally {
      activeUploads.value = Math.max(0, activeUploads.value - 1);
    }
  }

  async function openChunks(docId: number) {
    showChunkDrawer.value = true;
    loadingChunks.value = true;
    drawerData.value = null;
    chunkSearch.value = '';
    chunkPage.value = 1;
    try {
      drawerData.value = await getDocumentChunks(docId);
    } catch (err: any) {
      message.error(err?.message || '获取切片详情失败');
    } finally {
      loadingChunks.value = false;
    }
  }

  async function handleRetry(row: DocumentItem) {
    retryingId.value = row.id;
    try {
      await retryDocument(row.id);
      message.success(`已重新提交《${row.filename}》解析任务`);
      await refreshAll(true);
    } catch (err: any) {
      message.error(`重试失败：${err?.message || err}`);
    } finally {
      retryingId.value = null;
    }
  }

  async function handleDelete(docId: number) {
    try {
      await deleteDocument(docId);
      message.success('已删除文档及关联索引');
      await refreshAll();
    } catch (err: any) {
      message.error(err?.message || '删除失败');
    }
  }

  onMounted(() => {
    isPageActive = true;
    refreshAll();
  });
  onActivated(() => {
    isPageActive = true;
    refreshAll(true);
  });
  onDeactivated(() => {
    isPageActive = false;
    clearPollTimer();
  });
  onBeforeUnmount(() => {
    isPageActive = false;
    clearPollTimer();
  });
</script>

<style scoped>
  .kb-card {
    width: 220px;
    padding: 12px;
    border-radius: 8px;
    border: 1px solid rgba(148, 163, 184, 0.3);
    background: rgba(148, 163, 184, 0.06);
    cursor: pointer;
    transition: all 0.2s;
  }

  .kb-card:hover {
    border-color: #60a5fa;
  }

  .kb-card.is-active {
    border-color: #2563eb;
    background: rgba(37, 99, 235, 0.1);
  }

  .markdown-raw {
    white-space: pre-wrap;
    word-break: break-word;
    font-size: 12.5px;
    line-height: 1.6;
    background: rgba(148, 163, 184, 0.08);
    padding: 12px;
    border-radius: 6px;
    border: 1px solid rgba(148, 163, 184, 0.28);
  }
</style>
