<template>
  <div class="space-y-4">
    <n-card title="网关身份" size="small" :bordered="false">
      <n-descriptions v-if="profile" bordered :column="2" size="small">
        <n-descriptions-item label="用户名">{{ profile.username }}</n-descriptions-item>
        <n-descriptions-item label="角色">{{ profile.role }}</n-descriptions-item>
        <n-descriptions-item label="可访问部门">
          {{ profile.allowed_departments?.join(' / ') || '-' }}
        </n-descriptions-item>
        <n-descriptions-item label="最高密级">
          L{{ profile.max_security_level ?? 1 }}
        </n-descriptions-item>
        <n-descriptions-item label="审批权限">
          {{ profile.can_approve ? '可审批' : '不可审批' }}
        </n-descriptions-item>
        <n-descriptions-item label="认证方式">Java 网关 JWT</n-descriptions-item>
      </n-descriptions>
      <n-empty v-else description="尚未获取网关身份，请重新登录" />
    </n-card>

    <n-alert type="warning" :bordered="false">
      管理请求默认由 Java 网关 BFF 使用 JWT 转发，浏览器不再需要 Admin Key。以下凭证仅作为无网关会话时的应急直连，请定期轮换。
    </n-alert>

    <n-card title="应急直连凭证（可选）" size="small" :bordered="false">
      <n-form label-placement="top">
        <n-form-item label="Admin API Key">
          <n-input
            v-model:value="adminKey"
            type="password"
            show-password-on="click"
            placeholder="X-Admin-Key"
            autocomplete="off"
          />
        </n-form-item>
        <n-form-item label="Widget API Key">
          <n-input
            v-model:value="widgetKey"
            type="password"
            show-password-on="click"
            placeholder="X-Widget-Key"
            autocomplete="off"
          />
        </n-form-item>
        <n-space>
          <n-button type="primary" @click="save">保存</n-button>
          <n-button secondary @click="clearAdminKey">清除 Admin Key</n-button>
          <n-button secondary @click="clearWidgetKey">清除 Widget Key</n-button>
        </n-space>
      </n-form>

      <div class="mt-4 flex flex-wrap gap-2">
        <n-tag :type="adminKey ? 'success' : 'default'" size="small">
          Admin Key：{{ adminKey ? '已配置' : '未配置' }}
        </n-tag>
        <n-tag :type="widgetKey ? 'success' : 'default'" size="small">
          Widget Key：{{ widgetKey ? '已配置' : '未配置' }}
        </n-tag>
      </div>
    </n-card>
  </div>
</template>

<script setup lang="ts">
  import { onMounted, ref } from 'vue';
  import { useMessage } from 'naive-ui';
  import { getStoredGatewayProfile, type GatewayUserProfile } from '@/api/agent';

  const ADMIN_KEY = 'huida_admin_key';
  const WIDGET_KEY = 'huida_widget_key';

  const message = useMessage();
  const profile = ref<GatewayUserProfile | null>(getStoredGatewayProfile());
  const adminKey = ref('');
  const widgetKey = ref('');

  onMounted(() => {
    profile.value = getStoredGatewayProfile();
    adminKey.value = localStorage.getItem(ADMIN_KEY) || '';
    widgetKey.value = localStorage.getItem(WIDGET_KEY) || '';
  });

  function save() {
    if (adminKey.value.trim()) {
      localStorage.setItem(ADMIN_KEY, adminKey.value.trim());
    } else {
      localStorage.removeItem(ADMIN_KEY);
    }
    if (widgetKey.value.trim()) {
      localStorage.setItem(WIDGET_KEY, widgetKey.value.trim());
    } else {
      localStorage.removeItem(WIDGET_KEY);
    }
    message.success('凭证已保存');
  }

  function clearAdminKey() {
    localStorage.removeItem(ADMIN_KEY);
    adminKey.value = '';
    message.success('Admin Key 已清除');
  }

  function clearWidgetKey() {
    localStorage.removeItem(WIDGET_KEY);
    widgetKey.value = '';
    message.success('Widget Key 已清除');
  }
</script>
