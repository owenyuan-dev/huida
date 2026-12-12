/**
 * request.ts — axios 请求层示例（<HTTP_LAYER> 的 admin 实现参考）
 *
 * 详见 shared/skills/core/api-skill.md（通用请求层规范）
 * 接入者：替换 baseURL / token 存取 / 业务码处理为你的实际。
 */
import axios, { type AxiosInstance, type AxiosRequestConfig } from 'axios';
import { useUserStore } from '@/store/user';

const instance: AxiosInstance = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
  timeout: 15000,
});

// 请求拦截：注入 token
instance.interceptors.request.use((config) => {
  const userStore = useUserStore();
  if (userStore.token) {
    config.headers.Authorization = `Bearer ${userStore.token}`;
  }
  return config;
});

// 响应拦截：统一处理业务码 / 401 / 错误
instance.interceptors.response.use(
  (response) => {
    const { code, data, message } = response.data ?? {};
    // 约定：code === 0 表示成功（接入者按后端实际调整）
    if (code === 0) return data;
    // 业务错误
    return Promise.reject(new Error(message || '业务错误'));
  },
  (error) => {
    const status = error.response?.status;
    if (status === 401) {
      const userStore = useUserStore();
      userStore.logout();
      // 跳登录（携带 redirect）
      const redirect = encodeURIComponent(window.location.pathname);
      window.location.href = `/login?redirect=${redirect}`;
    }
    return Promise.reject(error);
  },
);

// 业务调用封装（<HTTP_CALLER> 等价）
export const request = {
  get: <T>(url: string, config?: AxiosRequestConfig) => instance.get<T>(url, config).then(r => r.data),
  post: <T>(url: string, data?: unknown, config?: AxiosRequestConfig) => instance.post<T>(url, data, config).then(r => r.data),
  put: <T>(url: string, data?: unknown, config?: AxiosRequestConfig) => instance.put<T>(url, data, config).then(r => r.data),
  delete: <T>(url: string, config?: AxiosRequestConfig) => instance.delete<T>(url, config).then(r => r.data),
};
