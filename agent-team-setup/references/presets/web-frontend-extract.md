# web-frontend 项目提取对照（只读）

> **性质**：参考展示，不是规范。席位划分、写范围与验证命令探测仍以 [`web.md`](web.md) 为准；本文件只回答「接手一个现有网页项目时，web-frontend 席位该提取哪些事实、怎么展示一致性与差异」。
>
> **只读纪律**：提取阶段只运行 `git status` / `git ls-files` / `find` / `grep` / `sed` / `cat` / 只读 `node -e` 等命令；**不修改网页项目、不运行会写盘的构建或安装命令**。所有结论必须给 `文件:行号` 或命令原文。

## 1. 项目画像（先判是不是 Web）

| 维度 | 要提取什么 | 当前项目实例 |
|---|---|---|
| 是否 Web | 有浏览器入口 / 有前端源码 / 有无独立部署 | 主线：`Siungo-Website/Code`、friends×6、`Orderflow`、`siungo-select`、`siungo-pet`、`siungo-token-cost`；边界：`dsh-personal-studio`（DSH 插件双半包）；非 Web：PySide6/CustomTkinter 桌面工具、微信小程序。 |
| 技术栈 | 前端框架 / 构建器 / 包管理器 / 后端语言 | 主线 Web 一致为 React 19 + Vite + Go；包管理器 npm/pnpm 并存；`dsh-personal-studio` 是 React 18 + tsdown + Node/Cordis。 |
| 入口 | `index.html`、`src/main.tsx`、`web/src/main.tsx`、`dsh.plugin.json` 等 | 按项目真实入口记录，不从目录名猜。 |

## 2. 提取维度与展示版式

每个维度按同一张表展示；没有就写「无 / 不适用」并给依据，不空着。

| 维度 | 提取项 | 证据来源 |
|---|---|---|
| 目录结构 | 前端根、后端根、源码目录、入口文件 | `README.md`、入口文件、`package.json`、`go.mod` |
| 设计令牌 | 令牌文件、数量、命名族、是否 Tailwind `@theme`、是否有权威复制件 | CSS / `tailwind.config.js` / tokens 文件 |
| 主题机制 | `html[data-theme]` / `.dark` class / 宿主令牌 / 无主题；首屏防闪烁、系统偏好、存储键名 | `index.html`、主题工具模块、CSS |
| API 契约 | base 前缀、版本段、单一 fetch 出口、凭证载体、错误信封形状 | `src/api/*`、`web/src/lib/*`、后端 handler / router |
| 验证命令 | `test` / `lint` / `typecheck` / `build` 的来源与真实命令，CI 中实际跑的命令 | 按 `web.md` §5 顺序探测；给 `文件:行号` |

## 3. 当前项目一致性 / 差异实例

### 3.1 一致点

- 主线 Web 项目统一 React 19 + Vite；后端统一 Go `net/http` + 纯 Go SQLite 驱动。
- 主线 API 统一 `/api` 前缀、无版本段；前端有单一 fetch 封装（上传/XHR 例外另记）。
- 6 个主站/静态站都有一条命令入口与 CI 配置。
- 证据：各项目 `package.json` / `go.mod` / `src/api` 与 `.github/workflows/ci.yml`。

### 3.2 差异点（事实差异，不等于违规）

- Tailwind v3 / v4 / 无并存：`siungo-select/tailwind.config.js` 对 `Code/src/index.css`、`Orderflow/web/vite.config.ts`。
- 令牌数量与命名从约 8 到 54 不等，权威 `tokens/palette.css` / `tokens/semantic.css` 未被复制进项目。
- 主题机制 `.dark` class 与 `html[data-theme]` 并存；`Orderflow/web/src/lib/theme.ts` 是当前正面样本。
- 凭证路线 HttpOnly Cookie + CSRF、Web Storage Bearer、宿主委托三种并存。
- 错误信封三种形状：顶层 `error` 字符串 / 嵌套 `error.code` / `{ok:false,...}`。
- 一条命令入口名不同：`check.sh` / `verify.sh` / `friends/test.sh` / `env -u NODE_ENV bash scripts/check.sh`。

### 3.3 边界项目：dsh-personal-studio

- 结构：host half（Node/Cordis）+ client half（React 18）双半包；注册进 better-sidebar。
- 令牌：本地零令牌定义，消费约 27 个宿主 CSS 变量；无自有主题。
- API：`/personal-studio/api/*`，`{ok:true,value}` / `{ok:false,error:{code,message}}` 信封；信任由宿主路由与 Origin/Host 围栏委托。
- 验证：无统一 check/CI，构建本身是主要闸门。
- 证据：`dsh-personal-studio/package.json`、`README.md`、`src/host/wire.ts`、`src/client/api.ts`、`src/host/trust-fence.ts`。

### 3.4 不可判 / 不适用

- 无本地 checkout 的项目（如 `studio` / `creator-studio`）不提取当前状态。
- 桌面工具与小程序不按 Web 站条款判定，只作边界对照。
- 本文件不判断测试数量是否真实达标；那要执行验证命令并另留原始输出。

## 4. 回报给 lead 的最小格式

```
项目：<名字>
判定：Web / 边界 Web / 非 Web（依据：文件:行号）
维度：<目录 / 令牌 / 主题 / API / 验证命令>
一致点：<每条带证据>
差异点：<每条带证据，不写“违规”>
不可判/不适用：<原因>
只读声明：本次未修改任何网页项目
```
