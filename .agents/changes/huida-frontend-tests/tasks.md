# huida-frontend-tests — Tasks

- [x] 新增 `web/src/lib/sse.test.ts`
- [x] 新增 `web/src/lib/http.test.ts`
- [x] `web/package.json` 增加 `test:unit` / `test`
- [x] `pnpm run test:unit` 通过
- [x] `pnpm run typecheck` 通过

## 验证

- `pnpm run test`：5 passed。
- `pnpm run build`：通过，首屏 gzip 229.4KB。
- 为支持 Node 类型剥离测试，`web/tsconfig.json` 开启 `allowImportingTsExtensions`。
