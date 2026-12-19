# Next.js 官网接入 Huida 客服

1. 将 `HuidaWidget.tsx` 复制到官网项目的 `components/` 或 `app/` 目录。
2. 在 `app/layout.tsx` 中渲染一次 `<HuidaWidget />`。
3. 在 Vercel 配置环境变量：

```bash
NEXT_PUBLIC_HUIDA_API_BASE=https://kb.owenyuan.dev/rag-api/api/v1
NEXT_PUBLIC_HUIDA_WIDGET_KEY=<WIDGET_API_KEY>
```

4. 确认 Huida 的 `CORS_ORIGINS` 已包含 `https://owenyuan.dev` 与 `https://www.owenyuan.dev`。

组件使用 `next/script` 的 `afterInteractive` 策略，不阻塞首屏；Widget Key 是公开标识，不是后台管理员密钥。
