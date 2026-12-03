#!/usr/bin/env python3
"""check-skills.py —— 按 skill-authoring 的条文检查本仓库技能。

用法：
    python skill-authoring/scripts/check-skills.py [--repo <仓库路径>]

检查项（括号内为条文编号，定义见 skill-authoring/references/standard.md）：
    M1  目录名 = frontmatter name，且只用小写英文与连字符
    M2  骨架构件齐全（触发加载检查块或显式调用契约块 / 定位段 / 完成后报告章）
    M3  frontmatter 六键齐全、顺序正确、无未列举键；last_updated 非空且为 YYYY-MM-DD
    P1  disable-model-invocation 仅允许 true（显式调用技能），false 等 no-op 值 FAIL
    M5  references/version.md 存在；version 与其表首行一致；last_updated 同日期
    M6  章节编号全阿拉伯且连续；§ 引用可唯一解析；无 §N 式中文数字引用
    M7  正文引用的具体文件路径存在（目录式/省略式引用不检查）；「见 `X` 技能」的 X 存在
    P2  不出现中文数字章节号
    P7  references/ 无孤儿文件（每个文件在 SKILL.md 里有 pointer）
    D4/D5 README 技能表、版本、目录结构块、徽章数字与磁盘一致

被 git 排除（.gitignore / .git/info/exclude）的技能目录视为本地私有，跳过全部检查。

只读脚本：不修改任何文件。退出码 0 = 全绿，1 = 有 FAIL。

能力边界：本脚本只做结构检查 —— frontmatter 六键、章节编号可解析、具体文件路径存在、
跨技能引用的技能目录存在、README 派生面一致。它不检查跨文件口径是否自洽、§ 引用
的语义指向、版本记录里叙述的史实、跨技能引用的路径回退写法，也不执行任何门禁命令。
项目级语义一致性由各仓库自己的门禁清单负责（例如 scripts/check-issue-pr-loop.py）。
全绿 ≠ 语义正确。
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

FRONTMATTER_KEYS = ["name", "description", "agent_created", "version", "last_updated", "author"]
OPTIONAL_KEYS = {"license", "platforms", "metadata", "disable-model-invocation"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
CN_NUM_HEADING = re.compile(r"^#{2,3}\s*[一二三四五六七八九十]+[、.]")
SKILL_HOME = Path.home() / ".dsh" / "skills"


def discover_skill_roots():
    """收集本机可能承载技能的根目录（只读，不写文件）。

    候选来源：
      1. ~/.dsh/skills/（filesystem root，历史文档里的默认位置）
      2. DSH_SKILLS_PATHS 环境变量（冒号分隔，显式注入）
      3. ~/.dsh/profiles/*/package.json 里 link: 指向的本地 bundle 的 skills/ 子目录
         —— 本机 dsh-tui 的 skill-filesystem 已 disabled，技能由 @local bundle 提供，
            只查 ~/.dsh/skills/ 会把上游真实技能误判为不存在（M7 误报）。
    """
    roots = [SKILL_HOME]
    extra = os.environ.get("DSH_SKILLS_PATHS", "")
    for part in extra.split(os.pathsep):
        if part:
            roots.append(Path(part).expanduser())

    profiles = Path.home() / ".dsh" / "profiles"
    for pkg in profiles.glob("*/package.json"):
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        deps = data.get("dependencies", {})
        if not isinstance(deps, dict):
            continue
        for spec in deps.values():
            if not isinstance(spec, str) or not spec.startswith("link:"):
                continue
            bundle = Path(spec[len("link:"):]).expanduser()
            for candidate in (bundle / "skills", bundle):
                if candidate.is_dir():
                    roots.append(candidate)
                    break
    # 去重并保持顺序
    seen, unique = set(), []
    for root in roots:
        key = str(root.resolve())
        if key not in seen:
            seen.add(key)
            unique.append(root)
    return unique


SKILL_ROOTS = discover_skill_roots()

results = []  # (skill_or_scope, ok: bool, code: str, message: str)


def record(scope, ok, code, message):
    results.append((scope, ok, code, message))


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        return None if not path.exists() else ""
    except UnicodeDecodeError:
        return None


def parse_frontmatter(text):
    """返回 (键值字典, 键顺序列表, 正文, frontmatter 起始行号)。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, [], text, 0
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, [], text, 0
    fm_lines = lines[1:end]
    order, values = [], {}
    for line in fm_lines:
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):(.*)$", line)
        if m:
            order.append(m.group(1))
            values[m.group(1)] = m.group(2).strip()
    body = "\n".join(lines[end + 1:])
    return values, order, body, end + 2


def headings(body):
    """返回 [(level, number, title, 行号)]，number 为 '3' 或 '3.1'，无编号则 None。"""
    out = []
    for i, line in enumerate(body.splitlines(), start=1):
        m = re.match(r"^(#{2,3})\s+(.*)$", line)
        if not m:
            continue
        level, title = len(m.group(1)), m.group(2).strip()
        num = re.match(r"^(\d+(?:\.\d+)?)[.、]?\s", title)
        out.append((level, num.group(1) if num else None, title, i))
    return out


def chapter_body(body, number):
    """取第 number 章的正文（H2 标题行之后到下一个 H2 之前）。"""
    lines = body.splitlines()
    start = None
    for i, line in enumerate(lines):
        m = re.match(r"^##\s+(\d+)[.、]?\s", line)
        if m and m.group(1) == str(number):
            start = i + 1
            continue
        if start is not None and re.match(r"^##\s+", line):
            return "\n".join(lines[start:i])
    return "\n".join(lines[start:]) if start is not None else None


def check_skill(repo, skill_dir):
    name = skill_dir.name
    text = read(skill_dir / "SKILL.md")
    if text is None:
        record(name, False, "M2", "SKILL.md 缺失或无法读取")
        return
    values, order, body, _ = parse_frontmatter(text)

    # M1 目录名 = name
    fm_name = values.get("name", "").strip().strip('"').strip("'")
    if fm_name != name:
        record(name, False, "M1", f"frontmatter name={fm_name!r} 与目录名 {name!r} 不一致")
    elif not NAME_RE.match(name):
        record(name, False, "M1", f"目录名 {name!r} 不符合小写英文+连字符")
    else:
        record(name, True, "M1", f"目录名 = name = {name}")

    # M3 六键齐全、顺序正确、无未列举键；last_updated 非空且为 YYYY-MM-DD
    problems = []
    missing = [k for k in FRONTMATTER_KEYS if k not in values]
    if missing:
        problems.append("缺键 " + "、".join(missing))
    unknown = [k for k in order if k not in FRONTMATTER_KEYS and k not in OPTIONAL_KEYS]
    if unknown:
        problems.append("未列举键 " + "、".join(unknown))
    listed = [k for k in order if k in FRONTMATTER_KEYS]
    if listed != [k for k in FRONTMATTER_KEYS if k in values]:
        problems.append(f"键顺序为 {listed}，应为 {FRONTMATTER_KEYS[:len(listed)]}")
    # 与 check-issue-pr-loop.py:387 的日期格式判据对齐：空值或坏格式都计入 M3 FAIL
    stamp = values.get("last_updated", "").strip().strip('"').strip("'")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp) is None:
        problems.append(f"last_updated 必须是非空 YYYY-MM-DD（实际 {stamp!r}）")
    if problems:
        record(name, False, "M3", "；".join(problems))
    else:
        record(name, True, "M3", "frontmatter 六键齐全、顺序正确，last_updated 格式正确")

    # P1 disable-model-invocation：只在显式调用技能上允许 true；false 等 no-op 值 FAIL
    invocation = values.get("disable-model-invocation")
    if invocation is None:
        record(name, True, "P1", "未声明 disable-model-invocation（模型可调用）")
    else:
        raw = invocation.strip()
        unquoted = not raw.startswith(('"', "'"))
        normalized = raw.strip('"').strip("'").lower()
        if unquoted and normalized == "true":
            if f"/{name}" not in body:
                record(name, False, "P1", "声明仅显式调用，但正文没有 /<name> 入口说明")
            else:
                record(name, True, "P1", "声明 disable-model-invocation: true（仅 /<name> 显式调用）")
        elif normalized in {"false", "no", "off", "0"}:
            record(name, False, "P1",
                   f"disable-model-invocation: {raw} 是 no-op，应整个键省略")
        elif normalized == "true":
            record(name, False, "P1",
                   f"disable-model-invocation: {raw} 是字符串，本地 bundle provider 只认布尔 true")
        else:
            record(name, False, "P1",
                   f"disable-model-invocation 取值 {raw!r} 不可移植（bundle provider 只认布尔 true），应写 true")

    # M2 骨架构件：模型可调用写触发加载检查块，仅显式调用写契约块（与 P1 取值联动）
    explicit_only = (
        invocation is not None
        and not invocation.strip().startswith(('"', "'"))
        and invocation.strip().lower() == "true"
    )
    block_marker = "显式调用契约" if explicit_only else "触发加载检查"
    if block_marker not in body:
        record(name, False, "M2", f"缺少{block_marker}块")
    elif not re.search(r"^定位：", body, re.M):
        record(name, False, "M2", "缺少以「定位：」开头的定位段")
    elif not re.search(r"^##\s+\d+[.、]\s*完成后报告", body, re.M):
        record(name, False, "M2", "缺少「完成后报告」章或未被编号")
    else:
        record(name, True, "M2", "骨架三要素齐全（触发/契约块 / 定位段 / 完成后报告）")

    # M5 version.md
    ver = values.get("version", "").strip().strip('"').strip("'")
    vfile = skill_dir / "references" / "version.md"
    if not vfile.exists():
        record(name, False, "M5", "缺少 references/version.md")
    else:
        vtext = read(vfile) or ""
        first_row = None
        for line in vtext.splitlines():
            if line.strip().startswith("|") and not re.match(r"^\|[\s:|-]+\|$", line.strip()):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if cells and re.match(r"^\d+\.\d+", cells[0]):
                    first_row = cells
                    break
        if first_row is None:
            record(name, False, "M5", "version.md 里找不到版本行")
        else:
            v_ver, v_date = first_row[0], (first_row[1] if len(first_row) > 1 else "")
            bad = []
            if v_ver != ver:
                bad.append(f"表首行版本 {v_ver} ≠ frontmatter {ver}")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp):
                bad.append(f"last_updated 必须是 YYYY-MM-DD（实际 {stamp!r}）")
            elif v_date != stamp:
                bad.append(f"表首行日期 {v_date} ≠ last_updated {stamp}")
            if bad:
                record(name, False, "M5", "；".join(bad))
            else:
                record(name, True, "M5", f"version {ver} @ {stamp} 与 version.md 一致")

    # P2 / M6 章节编号
    hs = headings(body)
    cn = [h for h in hs if CN_NUM_HEADING.match("#" * h[0] + " " + h[2])]
    if cn:
        record(name, False, "P2", "中文数字章节号：" + "、".join(h[2] for h in cn))
    else:
        record(name, True, "P2", "无中文数字章节号")

    h2 = [h for h in hs if h[0] == 2]
    h3 = [h for h in hs if h[0] == 3]
    seq = []
    for i, h in enumerate(h2, start=1):
        seq.append((h[1], str(i), h[2]))
    bad_seq = [f"{got or '无编号'} 应为 {want}（{title}）" for got, want, title in seq if got != want]
    if bad_seq:
        record(name, False, "M6", "H2 编号不连续：" + "；".join(bad_seq))
    else:
        record(name, True, "M6", f"H2 编号 1–{len(h2)} 连续")

    h3_bad = []
    per_chapter = {}
    for level, num, title, _ in h3:
        chapter = num.split(".")[0] if num and "." in num else None
        if chapter is None:
            h3_bad.append(f"H3 无 N.M 编号（{title}）")
            continue
        per_chapter.setdefault(chapter, []).append(int(num.split(".")[1]))
    for chapter, nums in per_chapter.items():
        if nums != list(range(1, len(nums) + 1)):
            h3_bad.append(f"第 {chapter} 章 H3 编号为 {nums}")
    if h3_bad:
        record(name, False, "M6", "H3 编号问题：" + "；".join(h3_bad))
    elif h3:
        record(name, True, "M6", f"H3 编号逐章连续（共 {len(h3)} 个）")

    # M6/M7 § 引用可解析
    scan = re.sub(r"§(\d+)\.(\d+)\s*[–—-]\s*(\d+)", r"§\1.\2 §\1.\3", body)
    refs = re.findall(r"§(\d+)(?:\.(\d+))?", scan)
    unresolved = []
    for chapter, item in refs:
        if chapter_body(body, chapter) is None:
            unresolved.append(f"§{chapter}" + (f".{item}" if item else "") + "（无此章）")
            continue
        if not item:
            continue
        if any(h[1] == f"{chapter}.{item}" for h in h3):
            continue
        cbody = chapter_body(body, chapter) or ""
        items = {int(m.group(1)) for m in re.finditer(r"^\s*(\d+)\.\s+\S", cbody, re.M)}
        if int(item) not in items:
            unresolved.append(f"§{chapter}.{item}（既无此 H3，也无此列表项）")
    if unresolved:
        record(name, False, "M7", "§ 引用无法解析：" + "、".join(sorted(set(unresolved))))
    else:
        record(name, True, "M7", f"§ 引用全部可解析（{len(refs)} 处）")

    # M7 路径引用
    paths = set(re.findall(r"`(references/[^`]+?)`", body)) | set(re.findall(r"\((references/[^)]+?)\)", body))
    paths |= set(re.findall(r"`(docs/adr/[^`]+?)`", body))
    bad_paths = []
    checked = 0
    for p in paths:
        clean = p.split("#")[0].strip()
        last = clean.rstrip("/").split("/")[-1]
        # 目录式（`references/`、`docs/adr/`）与省略式（`references/…`）是版面约定，不检查存在性
        if clean.endswith("/") or "…" in last or "." not in last:
            continue
        checked += 1
        if not (skill_dir / clean).exists():
            bad_paths.append(p)
    if bad_paths:
        record(name, False, "M7", "路径不存在：" + "、".join(sorted(bad_paths)))
    else:
        record(name, True, "M7", f"正文引用的 {checked} 个具体文件路径都存在")

    # M7 技能引用
    skill_refs = set(re.findall(r"`([a-z0-9][a-z0-9-]*)`\s*技能", body))
    skill_refs |= {t for t in re.findall(r"(?:见|交给|调用|复用)\s*`([a-z0-9][a-z0-9-]*)`", body) if "/" not in t and "." not in t}
    missing_skills = [
        s for s in sorted(skill_refs)
        if not (repo / s / "SKILL.md").exists()
        and not any((root / s / "SKILL.md").exists() for root in SKILL_ROOTS)
    ]
    if missing_skills:
        record(name, False, "M7", "引用的技能不存在：" + "、".join(missing_skills))
    elif skill_refs:
        record(name, True, "M7", f"引用的 {len(skill_refs)} 个技能都存在")

    # P7 references/ 孤儿文件
    refdir = skill_dir / "references"
    orphans = []
    if refdir.is_dir():
        for f in sorted(refdir.rglob("*")):
            if f.is_dir() or f.name.startswith("."):
                continue
            rel = f.relative_to(skill_dir).as_posix()
            short = f.relative_to(refdir).as_posix()
            if rel not in body and short not in body:
                orphans.append(rel)
    if orphans:
        record(name, False, "P7", "孤儿文件（正文无 pointer）：" + "、".join(orphans))
    elif refdir.is_dir():
        record(name, True, "P7", "references/ 无孤儿文件")


def check_readme(repo, skill_names):
    readme = repo / "README.md"
    if not readme.exists():
        record("README", False, "D5", "README.md 不存在")
        return
    text = read(readme) or ""

    linked = set(re.findall(r"\]\(\./([a-z0-9-]+)/\)", text))
    table = set(re.findall(r"^\|\s*\[`([a-z0-9-]+)`\]", text, re.M))
    missing_rows = sorted(set(skill_names) - table)
    extra_rows = sorted(table - set(skill_names))
    if missing_rows or extra_rows:
        msg = []
        if missing_rows:
            msg.append("技能表缺行：" + "、".join(missing_rows))
        if extra_rows:
            msg.append("技能表多行：" + "、".join(extra_rows))
        record("README", False, "D5", "；".join(msg))
    else:
        record("README", True, "D5", f"技能表 {len(table)} 行与磁盘技能一一对应")

    # 版本一致性
    bad_ver = []
    for m in re.finditer(r"^\|\s*\[`([a-z0-9-]+)`\]\(\./[^)]*\)\s*\|\s*([^|]+?)\s*\|", text, re.M):
        sname, rver = m.group(1), m.group(2)
        f = repo / sname / "SKILL.md"
        if not f.exists():
            continue
        vals, _, _, _ = parse_frontmatter(read(f) or "")
        fver = vals.get("version", "").strip().strip('"').strip("'")
        if fver != rver:
            bad_ver.append(f"{sname}: README {rver} ≠ frontmatter {vals.get('version', '?')}")
    if bad_ver:
        record("README", False, "D4", "版本不一致：" + "；".join(bad_ver))
    else:
        record("README", True, "D4", "技能表版本与 frontmatter 一致")

    # 徽章数字
    badge = re.search(r"badge/skills-(\d+)-", text)
    if not badge:
        record("README", False, "D5", "找不到 skills-N 徽章")
    elif int(badge.group(1)) != len(skill_names):
        record("README", False, "D5", f"徽章 skills-{badge.group(1)} ≠ 实际 {len(skill_names)} 个技能")
    else:
        record("README", True, "D5", f"徽章 skills-{badge.group(1)} 与实际技能数一致")

    # 目录结构块
    # 目录结构块缺失时记为 D5 FAIL，不能让 split("```")[1] 抛 IndexError 把门禁打崩。
    tree_sections = text.split("## 目录结构")
    tree_blocks = tree_sections[-1].split("```") if len(tree_sections) > 1 else []
    tree_body = tree_blocks[1] if len(tree_blocks) > 1 else ""
    missing_tree = sorted(s for s in skill_names if s not in tree_body)
    if missing_tree:
        record("README", False, "D5", "目录结构块缺技能：" + "、".join(missing_tree))
    else:
        record("README", True, "D5", "目录结构块覆盖全部技能")

    unused_links = sorted(linked - set(skill_names))
    if unused_links:
        record("README", False, "M7", "README 链接指向不存在的目录：" + "、".join(unused_links))


def git_ignored(repo, name):
    """被 git 排除的技能目录属本地私有（不入库、不推送），不参与仓库一致性检查。"""
    try:
        proc = subprocess.run(["git", "-C", str(repo), "check-ignore", "-q", name],
                              capture_output=True)
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0


def main():
    ap = argparse.ArgumentParser(description="按 skill-authoring 的条文检查本仓库技能")
    ap.add_argument("--repo", default=None, help="仓库根目录（默认取本脚本向上两级）")
    args = ap.parse_args()
    repo = Path(args.repo).resolve() if args.repo else Path(__file__).resolve().parents[2]
    if not (repo / "README.md").exists():
        print(f"× 找不到仓库根目录：{repo}")
        return 2

    candidates = sorted(d for d in repo.iterdir() if d.is_dir() and not d.name.startswith(".") and (d / "SKILL.md").exists())
    private = [d.name for d in candidates if git_ignored(repo, d.name)]
    skill_dirs = [d for d in candidates if d.name not in private]
    stray = sorted(d.name for d in repo.iterdir() if d.is_dir() and not d.name.startswith(".") and not (d / "SKILL.md").exists())

    print(f"# check-skills.py —— {repo}")
    print(f"# 检查 {len(skill_dirs)} 个技能：{', '.join(d.name for d in skill_dirs)}")
    if private:
        print(f"# 注意：以下技能目录被 git 排除（本地私有，不入库、不推送），已跳过 —— {', '.join(private)}")
    if stray:
        print(f"# 注意：以下目录不含 SKILL.md，已跳过 —— {', '.join(stray)}")
    print()

    for d in skill_dirs:
        check_skill(repo, d)
    check_readme(repo, [d.name for d in skill_dirs])

    failures = 0
    scope_now = None
    for scope, ok, code, message in results:
        if scope != scope_now:
            print(f"## {scope}")
            scope_now = scope
        mark = "OK  " if ok else "FAIL"
        if not ok:
            failures += 1
        print(f"  [{mark}] {code:4s} {message}")

    print()
    if failures:
        print(f"× {failures} 项 FAIL —— 修好再继续（条文定义见 skill-authoring/references/standard.md）")
        return 1
    print(f"√ 全部通过（{len(results)} 项检查）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
