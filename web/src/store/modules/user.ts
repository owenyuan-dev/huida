import { defineStore } from 'pinia';
import { store } from '@/store';
import { ACCESS_TOKEN, CURRENT_USER, IS_SCREENLOCKED } from '@/store/mutation-types';
import { ResultEnum } from '@/enums/httpEnum';
import {
  clearGatewaySession,
  fetchGatewayMe,
  getGatewayToken,
  loginGateway,
  type GatewayUserProfile,
} from '@/api/agent';
import { permissionsForRole, type PermissionOption } from '@/config/permission';
import { storage } from '@/utils/Storage';

export type UserInfoType = {
  username: string;
  email: string;
  role?: string;
  allowed_departments?: string[];
  max_security_level?: number;
  can_approve?: boolean;
};

export interface IUserState {
  token: string;
  username: string;
  welcome: string;
  avatar: string;
  permissions: PermissionOption[];
  info: UserInfoType;
}

export const useUserStore = defineStore({
  id: 'app-user',
  state: (): IUserState => ({
    token: storage.get(ACCESS_TOKEN, '') || getGatewayToken(),
    username: '',
    welcome: '',
    avatar: '',
    permissions: [],
    info: storage.get(CURRENT_USER, {}) as UserInfoType,
  }),
  getters: {
    getToken(): string {
      return this.token;
    },
    getAvatar(): string {
      return this.avatar;
    },
    getNickname(): string {
      return this.username;
    },
    getPermissions(): PermissionOption[] {
      return this.permissions;
    },
    getUserInfo(): UserInfoType {
      return this.info;
    },
  },
  actions: {
    setToken(token: string) {
      this.token = token;
    },
    setAvatar(avatar: string) {
      this.avatar = avatar;
    },
    setPermissions(permissions: PermissionOption[]) {
      this.permissions = permissions;
    },
    setUserInfo(info: UserInfoType) {
      this.info = info;
    },
    applyProfile(profile: GatewayUserProfile) {
      this.username = profile.username;
      this.info = {
        username: profile.username,
        email: '',
        role: profile.role,
        allowed_departments: profile.allowed_departments,
        max_security_level: profile.max_security_level,
        can_approve: profile.can_approve,
      };
      this.permissions = permissionsForRole(profile.role);
    },
    applyGatewaySession(token: string, profile: GatewayUserProfile) {
      const ex = 7 * 24 * 60 * 60;
      storage.set(ACCESS_TOKEN, token, ex);
      storage.set(CURRENT_USER, { ...profile }, ex);
      storage.set(IS_SCREENLOCKED, false);
      this.setToken(token);
      this.applyProfile(profile);
    },
    async login(params: { username: string; password: string }) {
      try {
        const session = await loginGateway(params.username, params.password);
        this.applyGatewaySession(session.token, session.user);
        return { code: ResultEnum.SUCCESS, message: '' };
      } catch (error) {
        return {
          code: ResultEnum.ERROR,
          message: error instanceof Error ? error.message : '登录失败',
        };
      }
    },
    async getInfo() {
      const profile = await fetchGatewayMe();
      this.applyProfile(profile);
      const ex = 7 * 24 * 60 * 60;
      storage.set(CURRENT_USER, { ...profile }, ex);
      return { ...profile, permissions: this.permissions };
    },
    async logout() {
      clearGatewaySession();
      this.setPermissions([]);
      this.setUserInfo({ username: '', email: '' });
      this.setToken('');
      this.username = '';
      this.avatar = '';
      storage.remove(ACCESS_TOKEN);
      storage.remove(CURRENT_USER);
    },
  },
});

export function useUser() {
  return useUserStore(store);
}
