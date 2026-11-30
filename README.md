# shellcrash-yaml-fallback-sync

定时拉取 ShellCrash 默认分支上的最新 YAML，对地区节点组改为 `select` 手动选择、对 `.mrs` 规则源做地址改写、并在 `🤖 AI 平台` / `🕹️ 游戏平台` 分组中追加引用后提交回仓库。

## 上游来源

- 仓库：`juewuy/ShellCrash`
- 文件：`rules/clash_providers/DustinWin_RS_Full_NoAds.yaml`
- 分支：每次运行时动态查询仓库默认分支
- 说明：本仓库先同步 ShellCrash 上游 YAML，再对生成结果做本地转换

## mrs 规则源

- 现有 `rule-providers` 中的 `.mrs` 文件下载地址统一改写为 DustinWin 官方源
- 官方源：`https://github.com/DustinWin/ruleset_geodata/releases/download/mihomo-ruleset/<name>.mrs`
- 示例：`media.mrs` 对应 `https://github.com/DustinWin/ruleset_geodata/releases/download/mihomo-ruleset/media.mrs`
- 当前不会新增或删除规则集，仅替换 YAML 中已有 `.mrs` 的下载地址

## 生成结果

- 输出文件：`generated/DustinWin_RS_Full_NoAds.yaml`
- 改写内容：
  - 移除 `♻️ 自动选择` 分组及其在各策略组（如 `🚀 节点选择`）中的引用
  - 5 个地区节点组（`🇭🇰 香港节点`、`🇹🇼 台湾节点`、`🇯🇵 日本节点`、`🇸🇬 新加坡节点`、`🇺🇸 美国节点`）由 `type: url-test` 改写为 `type: select`，并移除 `interval` 与 `tolerance`，避免节点自动切换
  - `🤖 AI 平台` 分组的 `proxies` 列表在 `🚀 节点选择` 之后插入 `👉 手动选择` 引用，便于在 AI 平台分组中锁定固定节点
  - `🕹️ 游戏平台` 分组的 `proxies` 列表末尾追加 `🎯 本地直连` 引用，便于在游戏平台分组中手动切换为直连（上游该分组默认无直连选项，追加到末尾不改变默认首选）
  - 所有 `rule-providers` 里的 `.mrs` 下载地址改写为 DustinWin 官方源
- 保持不变：`👑 高级节点`、`📉 省流节点` 仍保持上游 `type: url-test`
- 前置依赖：上游必须保留 5 个地区节点组以及 `👉 手动选择`、`🤖 AI 平台`、`🎯 本地直连`、`🕹️ 游戏平台` 的定义，否则同步会失败退出

## 本地运行

```bash
python3 -m unittest tests.test_sync_yaml -v
python3 scripts/sync_yaml.py
python3 scripts/sync_yaml.py --check
```

## 故障切换脚本（已弃用）

> `scripts/mihomo-failover.sh` 已标记为 **DEPRECATED**：地区节点组恢复 `url-test` 类型后，Mihomo 不接受对 `url-test` 组 `PUT /proxies` 切换 `now`，脚本里 `switch_node` 调用对地区组无实际效果；AI 平台路径若已切到 `👉 手动选择` 并锁定固定节点，脚本因追不到地区组而自动跳过。脚本与 `tests/test_mihomo_failover.py` 仅作历史参考保留，CI 不再执行 failover 相关测试，建议从 cron 中移除调用。

## 自动化

GitHub Actions 支持：

- 手动触发
- 每天定时同步
- 仅当 `generated/DustinWin_RS_Full_NoAds.yaml` 变化时才提交到 `main`
