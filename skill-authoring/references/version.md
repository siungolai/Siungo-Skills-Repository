# skill-authoring 修订记录

> 按时间倒序。每条对应 `SKILL.md` frontmatter 里的 `version` 与 `last_updated`。

| 版本 | 日期 | 变更 |
|---|---|---|
| 1.2.0 | 2026-12-03 | P1 从「一律禁止 `disable-model-invocation`」改为条件允许 `true`：当前 DSH 以 `/name` 手势作为显式调用技能的唯一入口，`dsh-skill-filesystem` 与本地 bundle provider 都把该键映射为 `modelInvocable: false`；同步 `standard.md`（M3 可选键 + P1 条文与理由）、`check-skills.py`（可选键与 P1 取值校验，`false` 等 no-op 值仍 FAIL）、`checklist.md` A4、`templates.md`（frontmatter 注释与调用契约说明）、README 技能表。评审打回后收紧：P1 只认未加引号的布尔 `true`（`yes`/`on`/`1` 在本地 bundle provider 的严格相等判断下不生效），并校验正文有 `/<name>` 入口；M2 构件 3 接受「触发加载检查块」或「显式调用契约块」，修掉「按新 P1 写必撞 M2」的矛盾；复审后进一步把 M2 与 P1 取值联动（`true` 技能必须写契约块，不能留触发块），布尔 `true` 大小写不敏感。 |
| 1.1.6 | 2026-12-02 | 修 `check-skills.py` M7 误报：技能存在性不再只查 `~/.dsh/skills/`，改为同时扫描 `DSH_SKILLS_PATHS` 与 profile `link:` 指向的本地 bundle `skills/`，使 dsh-tui（skill-filesystem 已 disabled）下由 bundle 提供的上游技能（如 `code-review`）不再被误判为不存在；`skills-structure` 门禁恢复全绿。 |
| 1.1.5 | 2026-11-19 | 去冗余：standard.md「check-skills.py 第 4、5、6 项」失效引用改为「运行无 FAIL」；checklist 删能力边界第三次复述；SKILL.md 职责清单压成指针。 |

| 1.1.4 | 2026-11-19 | `check-skills.py` 的 README 目录结构块校验在缺节时改为记 D5 FAIL，不再因 `split("```")[1]` 抛 IndexError 把门禁打崩。 |
| 1.1.3 | 2026-11-15 | 说明 check-skills.py 能力边界，要求项目级语义门禁与人工核对跨文件口径 |
| 1.1.2 | 2026-10-27 | `check-skills.py` 增加 git 排除识别：被 `.gitignore` / `.git/info/exclude` 排除的技能目录视为本地私有（不入库、不推送），跳过 M1–P7 与 README 一致性统计，运行时会打印一行跳过提示。起因是 `norman-design-everyday-things`（第三方版权作品的衍生笔记）按用户决定留作本地私有，若继续计入技能数与 README 技能表，会让公开仓库的徽章与表格指向不存在的目录。 |
| 1.1.1 | 2026-10-24 | 上游 mattpocock 技能换用原名版本地 bundle：`@vinvcn/dsh-mattpocock-skills-zh`（构建期给每个 `name` 加 `zh-` 前缀，导致 `/grill-me` 等仓库原名无法调用）已从两个 profile 卸下，改为本地 bundle `mattpocock-skills-zh-local`（用上游同一套构建脚本以 `SKILL_PREFIX=''` 重跑生成，37 个技能名 = 上游原名）。`external-skills.md` 的台账行、位置列、「上游命名规则」节随之改为原名版事实；`~/.dsh/skills/` 下 37 个软链由 `zh-<name>` 改为 `<name>`。SKILL.md / standard.md / templates.md / agent-team-setup / reference-archive 里引用上游技能的写法由 `zh-<name>` 统一改回原名（`check-skills.py` 的 M7 按 `~/.dsh/skills/<name>/SKILL.md` 查找）。README 技能表简介同步。 |
| 1.1.0 | 2026-10-24 | 修订 `references/external-skills.md` 台账，使其与磁盘相符：上游 mattpocock 技能的真实形态从「`~/.dsh/skills/` 下 29 个 + `.installed-manifest.json`」（该 manifest 从未存在，属失实引用）改为「web 与 dsh-tui 两个 profile 的 node_modules 插件包 `@vinvcn/dsh-mattpocock-skills-zh` v1.3.1 共 37 个 `zh-*` 技能 + `~/.dsh/skills/zh-*` 软链」；补登本地 bundle `glue-engineer` 与随包的 `dsh-tui-guide`；删除磁盘上已不存在的 `handoff-doc`、`raw-moving`、`~/.dsh/.agent-presets/siungo-web/` 三行，`office-*` 行改为 npx 缓存里的真实路径并补齐 `office-export-pdf`/`office-render`/`office-recalculate`。新增两节：dsh 的 filesystem roots（rank 100–600，dsh-tui 已 disabled）与 pnpm 的 `skills.dirs`（只满足 approve 前置校验，与 dsh 能否加载无关）的机制区分，以及上游 `zh-` 前缀命名规则（含"裸写技能名不重写"的已知局限）。SKILL.md 与 standard.md / templates.md 里引用上游技能的写法统一改为带 `zh-` 前缀（此前 `check-skills.py` 的 M7 判 `code-review` 不存在）。 |
| 1.0.0 | 2026-10-03 | 首次创建：把此前散落在四个自建技能里的成文约定提炼为一份规范——管辖范围（本仓库自建技能）、六个必备 + 两个条件性构件的规定骨架、frontmatter 六键、全阿拉伯章节编号与 `§` 引用解析规则、M/D/P 三档条文、按场景分组的自检清单、四份模板、仓库外技能台账，以及 `scripts/check-skills.py` 校验脚本。 |
