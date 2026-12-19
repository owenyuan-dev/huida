<template>
  <NConfigProvider
    v-if="!isLock"
    :locale="naiveLocale"
    :theme="getDarkTheme"
    :theme-overrides="getThemeOverrides"
    :date-locale="naiveDateLocale"
  >
    <AppProvider>
      <RouterView />
    </AppProvider>
  </NConfigProvider>

  <transition v-if="isLock && $route.name !== 'login'" name="slide-up">
    <LockScreen />
  </transition>
</template>

<script lang="ts" setup>
  import { computed, onMounted, onUnmounted } from 'vue';
  import { darkTheme } from 'naive-ui';
  import { LockScreen } from '@/components/Lockscreen';
  import { AppProvider } from '@/components/Application';
  import { useScreenLockStore } from '@/store/modules/screenLock.js';
  import { useRoute } from 'vue-router';
  import { useDesignSettingStore } from '@/store/modules/designSetting';
  import { useLocaleStore } from '@/store/modules/locale';
  import { naiveLocales } from '@/locales';
  import { DEFAULT_LOCALE } from '@/locales/types';
  import { lighten } from '@/utils/index';

  const route = useRoute();
  const useScreenLock = useScreenLockStore();
  const designStore = useDesignSettingStore();
  const localeStore = useLocaleStore();

  // naive-ui 语言包跟随当前语言切换
  const naiveLocale = computed(() => naiveLocales[localeStore.locale ?? DEFAULT_LOCALE].locale);
  const naiveDateLocale = computed(
    () => naiveLocales[localeStore.locale ?? DEFAULT_LOCALE].dateLocale
  );
  const isLock = computed(() => useScreenLock.isLocked);
  const lockTime = computed(() => useScreenLock.lockTime);

  /**
   * @type import('naive-ui').GlobalThemeOverrides
   */
  const getThemeOverrides = computed(() => {
    const appTheme = designStore.appTheme;
    const lightenStr = lighten(designStore.appTheme, 6);
    return {
      common: {
        primaryColor: appTheme,
        primaryColorHover: lightenStr,
        primaryColorPressed: lightenStr,
        primaryColorSuppl: appTheme,
      },
      LoadingBar: {
        colorLoading: appTheme,
      },
    };
  });

  const getDarkTheme = computed(() => (designStore.darkTheme ? darkTheme : undefined));

  let timer: number | undefined;

  const timekeeping = () => {
    if (timer) clearInterval(timer);
    if (route.name == 'login' || isLock.value) return;
    // 设置不锁屏
    useScreenLock.setLock(false);
    // 重置锁屏时间
    useScreenLock.setLockTime();
    timer = window.setInterval(() => {
      // 锁屏倒计时递减
      useScreenLock.setLockTime(lockTime.value - 1);
      if (lockTime.value <= 0) {
        // 设置锁屏
        useScreenLock.setLock(true);
        if (timer) clearInterval(timer);
      }
    }, 1000);
  };

  let a11yObserver: MutationObserver | null = null;

  function applyA11yFixes(root: ParentNode) {
    root.querySelectorAll('[role="heading"]:not([aria-level])').forEach((el) => {
      el.setAttribute('aria-level', '3');
    });
    root.querySelectorAll('i.n-icon[role="img"]:not([aria-label]):not([aria-hidden])').forEach((el) => {
      el.setAttribute('aria-hidden', 'true');
    });
    root.querySelectorAll('img:not([alt])').forEach((el) => {
      el.setAttribute('alt', '');
    });
    root.querySelectorAll('button:not([aria-label]):not([title])').forEach((btn) => {
      if ((btn.textContent || '').trim()) return;
      const inputNumber = btn.closest('.n-input-number');
      if (inputNumber) {
        const steppers = Array.from(inputNumber.querySelectorAll('button'));
        btn.setAttribute('aria-label', btn === steppers[0] ? '减少数值' : '增加数值');
        return;
      }
      btn.setAttribute('aria-label', '操作');
    });
  }

  onMounted(() => {
    document.addEventListener('mousedown', timekeeping);
    applyA11yFixes(document);
    a11yObserver = new MutationObserver((mutations) => {
      for (const mutation of mutations) {
        mutation.addedNodes.forEach((node) => {
          if (node instanceof Element) applyA11yFixes(node);
        });
      }
    });
    a11yObserver.observe(document.body, { childList: true, subtree: true });
  });

  onUnmounted(() => {
    if (timer) clearInterval(timer);
    document.removeEventListener('mousedown', timekeeping);
    a11yObserver?.disconnect();
    a11yObserver = null;
  });
</script>
