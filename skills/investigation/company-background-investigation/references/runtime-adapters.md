# 跨 agent 运行

完整调查先按[逐案硬门槛](coverage.md)登记。采集量、原件数、分支通过和平台登录分别统计。正式验收看 investigation_run.py audit 的 full_research_ready。

目录：安装与调用；能力映射；路径与运行；交付模式；资料隔离；协作。

## 安装与调用

解压后保留完整 `company-background-investigation/` 文件夹，其中 `SKILL.md` 是入口，`references/` 是调查规范，`scripts/` 和 `assets/` 是资料检查与 HTML 构建资源。仅复制入口文件会丢失参考资料和模板。

先查看效果可直接用浏览器打开 `assets/example-report.html`，其全部资料为虚构样例。正式调查按独立公司资料生成新文件。

### 原生支持 Agent Skills 的环境

支持 ZIP 导入的产品，在技能管理界面上传本包并启用。Claude 的官方上传格式采用单个顶层技能目录；本包按此组织。

本地安装选择下列一种作用域，将整个技能文件夹复制到对应目录：

| 宿主 | 当前用户可用 | 当前项目可用 | 直接调用 |
| --- | --- | --- | --- |
| Claude Code | `~/.claude/skills/company-background-investigation/` | `<项目>/.claude/skills/company-background-investigation/` | `/company-background-investigation 调查目标公司` |
| Codex CLI / IDE | `~/.agents/skills/company-background-investigation/` | `<项目>/.agents/skills/company-background-investigation/` | `$company-background-investigation 调查目标公司` |

`~` 表示当前用户的主目录；个人与项目目录二选一即可。安装后在宿主的技能列表中确认名称，再发起调查。其他 Agent Skills 客户端按其文档选择安装目录。

### 使用通用文件读取能力

把解压目录放进 agent 可读取的工作区，发送：

```text
请先读取 company-background-investigation/SKILL.md，按其工作流程调查：
公司或品牌：［填写名称］
官网或法域：［填写已知线索］
调查目的：［入职 / 合作 / 投资研究 / 其他］
重点：［股东、核心人物、资本链、实际案例等］

以该公司为中心逐层延伸人物、关联企业、产品和运营关系。
按需要读取技能目录中的参考文件、模板和脚本，完成公开检索、
证据归档、神经网络图和自包含 HTML；同时保存结构化调查数据。
```

继续旧报告时，附上实际报告与可用的原数据，再补充：

```text
以附件作为基线，保留已认可的目录、核心问题、完整档案与交互。
把新增证据和更正回填到所有受影响的位置，并保留资料来源与历史。
```

只有对话输入、没有文件读取能力时，将 `SKILL.md` 及任务所需参考内容粘贴为上下文。具体完成范围按第三节的能力模式执行。

### 安装说明的官方依据

安装路径及格式核对日期：2026-11-04。

- [Agent Skills 规范](https://agentskills.io/specification)：目录、frontmatter 与相对资源路径。
- [Claude Code Skills](https://code.claude.com/docs/en/skills)：个人与项目目录、直接调用、跨端字段。
- [Codex Skills](https://learn.chatgpt.com/docs/build-skills)：本地技能目录与调用。
- [Claude 技能打包说明](https://support.claude.com/en/articles/12512198-how-to-create-custom-skills)：ZIP 顶层目录结构。

## 一、按能力映射工具

本技能使用标准 `SKILL.md` 入口和相对资源目录。宿主读取入口后，按任务需要再读 references；脚本和模板在需要构建时使用。

| 工作 | 所需能力 | 执行方式 |
| --- | --- | --- |
| 查询当前事实 | 互联网检索、网页读取 | 用可用搜索引擎发现来源，再打开原始页面或附件；记录原始 URL 与访问日期 |
| 读取用户资料与历史成稿 | 本地文件或用户授权的文档服务 | 先取得实际内容，再建立版本基线 |
| 读取登记附件和截图 | PDF/表格读取、浏览器或受支持截图 | 记录页码、行号、产品 ID、界面与日期 |
| 维护结构化证据与研究过程 | UTF-8 JSON 文件读写 | 按 data-model.md 创建 dossier.json；按 research-ledger.md 单独保存队列、查询、轮次与覆盖 |
| 构建离线报告 | Python 3.10+、本地文件读写 | 执行随附标准库脚本，无需安装第三方 Python 或 JavaScript 包 |
| 查看交互 | 现代浏览器或宿主 HTML 预览 | 打开产物，检查搜索、图谱、档案、图片、移动布局与打印 |
| 保存交付 | 本地输出或宿主附件服务 | 保存 HTML 与 JSON，给出可访问路径或附件 |

宿主的 API、插件名、引用语法和模型型号由实际环境决定。不要将另一环境的工具调用复制为当前工具调用。正文来源使用原始网页链接；聊天采用宿主支持的引用或标准 Markdown 链接。

## 二、统一入口

`S` 是本技能目录，`W` 是独立的案件目录，`R="$S/scripts/investigation_run.py"`。基础流程用 Python 3.10+ 标准库。路径用引号，Windows 可用 `py -3 -X utf8`。本节的命令均可在技能目录之外执行。

### 1. 选一条开案路线

先取得用户明确指定的本案去重全文篇数 `N`。没有数字时先问并等待，暂不检索、派工或运行采集。首次开案带 `--works "$N"`。同案续查查看 `status` 的 `requested_works` 和 `remaining_works`，旧案缺数时先补登记。仅当用户明确更改额度时，用原目录再次运行 `start --work "$W" --works "$N"` 更新累计数。

| 目的 | 执行 |
| --- | --- |
| 新调查 | `python3 -B "$R" start --work "$W" --works "$N" --target "法律全称或品牌"`。默认 `full`，可用 `--root-id` 设置根 ID，缺省 `co-root`。填入真实资料截至日、主体和经核证的事实。 |
| 用户指定局部问题、仅限给定材料、明确阶段稿 | 首次 start 增加 `--scope limited --scope-note "仅核对所给两份公告里的交易角色与生效条件"`。换成本案可公开的范围。即使仅有一问，也把该题与实读材料、主张、分支接好。 |
| 在旧稿上开展更新 | 在 W 保留基线 `previous.json` 与待改 `dossier.json`，带上相对路径所需的图片和证据。用 `start --work "$W" --works "$N" --scope update` 建本次日志。已有日志作为历史基线另存。 |
| 续查 | `python3 -B "$R" status --work "$W"` 只读进度。直接沿用工作目录。恢复采集用 resume。切换范围时另建案件目录，转入原始档案、日志、材料与采集检查点，保留旧版本。 |
| 仅改报告呈现 | `python3 -B "$S/scripts/build_report.py" "$W/dossier.json" --out "$W/company-report.html"`。保留原资料日期和来源，无须国内技能或 Node。 |

已有 `dossier.json` 和 `research-ledger.json` 时入口沿用二者。新建的空底稿特意保留空日期，真实访问日、法律主体、问题和结论由研究者填写。转存时保留相对路径。原件、正文、凭据和实际任务产物均在技能目录之外。

### 2. 需要国内平台时，在开案前准备计划

优先复用宿主允许的已有连接。检查本次指定的能力声明、已授权配置引用和可用命令，先完成允许的环境准备，再汇总需要用户处理的动作。安装同级 `research-cn-platforms/` 或在调用中加 `--cn-skill "该技能的绝对目录"`。也可用 `CN_SKILL`。入口按同级目录和技能元数据查找，再检查 PATH 上属于该技能的 `opencli_access.py`。只指定可信安装目录。

任务文件 `tasks.json` 使用只读清单。以下为沪市公告目录示例，替换为实际证券、市场、日期和页数。股票代码为字符串。首次只探少量结果。

```json
{"tasks":[{"id":"window","platform":"eastmoney","command":"announcements","args":{"stock":"600000","market":"SHA","begin":"2025-03-01","end":"2025-04-30","page_size":3},"max_pages":2}]}
```

把宿主实际允许的能力写入独立的 `caps.json`。例如宿主允许公开 HTTP、当前无浏览器时可用 `{"public_http":true,"browser":false}`。能力未知就保留 null 或省略。定向取附件还须在 `allow_hosts` 列精确域名。不能用本地文件授予宿主尚未允许的访问权限。

```bash
R="$S/scripts/investigation_run.py"
python3 -B "$R" start --work "$W" --works "$N" --target "目标公司" --manifest "$W/tasks.json" --capabilities "$W/caps.json"
python3 -B "$R" collect --work "$W" --capabilities "$W/caps.json" --page-budget 1
python3 -B "$R" resume --work "$W" --capabilities "$W/caps.json"
```

- 首次已经开案，后续新增采集任务时使用原 `start --work "$W" --manifest "$W/tasks.json" --capabilities "$W/caps.json"` 复查，或直接向 collect 传入完整新清单。保留旧任务的 ID 和条件，扩大读取上限可增加 `max_pages`。新参数或新查询另建任务 ID。
- 只有 OpenCLI 路线需要 Node ≥20.18.1 和锁定的 OpenCLI 2.1.0。宿主允许安装时，在上述带清单的命令中加 `--setup`，调用采集技能的锁文件及 npm ci，隔离缓存。不改全局环境。也可用 `--cache-dir "已准备的版本缓存"` 或 `--package "已有的 @jackwener/opencli 包目录"`，后续采集命令重复传入相同运行时参数。需要核对命令参数时用 `python3 -B "$CN_SKILL/scripts/opencli_access.py" doctor` 加相同缓存参数。MCP 可选。平台命令和登录条件以对应技能的 SKILL.md 及实际探测为准。
- 原材料保存在 `collection/`。先读 `evidence.jsonl` 的 title、source_id、query_context、content_scope 和 collection_status。目录记录只用于选件。对选中的公告，把 `{"id":"body","platform":"eastmoney","command":"content","args":{"art_code":"实际完整编号"},"max_pages":5}` 追加到 tasks。核对分段数、编号、标题和 `query_context.attachment_url`。
- 附件 URL 取自真实来源。精确域名已获准时追加 `{"id":"attachment","platform":"public-http","command":"fetch","args":{"url":"实际公开HTTPS地址"}}`。随后用 `collect --work "$W" --manifest "$W/tasks.json" --capabilities "$W/caps.json"`。遇到私有或短时签名地址时，改由原获授权客户端阅读或交回脱敏材料。
- 使用其他允许的搜索、连接器和浏览器时，同步查原发布方、公开登记与对手方，不等待某一站登录。宿主导出可由国内技能的 import 接入原任务，再用 `read --work "$W" --collection "$W/collection"` 对账。离线阅读用户已提供的文件可跳过整个采集阶段。

### 3. 一次说清缺项

`environment` 列当前可探测的工具及宿主声明。`collection.tasks` 逐项区分准备、实际读取、等待和阻塞。已安装命令、浏览器连通、用户登录、服务权益和业务查询成功分别核对。登录在原客户端完成。只在已获授权的配置引用内检查连接；不遍历电脑，不要求用户在聊天中提供 Cookie、令牌、签名 URL、密码或 API 密钥。

| 状态 | 操作 |
| --- | --- |
| `notice.action=create/update/close/silent` | 按同一个 notice_id 和 revision 展示或更新一次。items 是现有缺项，new_items 只含新增或变化的动作。无变化时安静续查。对话宿主只发一次合并请求，说明在哪个原客户端完成、哪些来源仍可继续。 |
| `needs_setup / needs_configuration / needs_connector` | PA 先在权限内处理工具版本、网络准入和连接。缺浏览器时继续公开来源。 |
| `needs_login / needs_entitlement / host_handoff` | 复用已选浏览器及官方连接。由用户在原服务续登、完成验证或确认实际所需权益。收费操作使用宿主已批准的范围与额度。只有状态发生变化才复查。 |
| `ready / partial / bounded / done / empty` | 准备状态只表示可试查。分别记录本轮已取页、剩余页和是否明确终页。bounded 只有范围内样本。终页只覆盖该任务查询条件。 |
| `next_retry_at / reconcile` | 先查收据和本地归档。未到允许时间或结果未确认时暂停该分支，其他分支照常进行。检查点与账号作用域沿用采集技能的规则。 |

`status` 不联网。采集中断后用 `resume` 传当前能力文件，复用已完成任务和原页序。遇到多账号时由宿主选择已授权的唯一配置或一次询问使用哪一个。登录确认只触发复查。保留真实失败回执。原账号已在原处核对，或中断回执已经对账后，才对相应任务加 `--review-task 原任务ID`。

### 4. 读材料、写实证、生成报告

```bash
python3 -B "$R" read --work "$W" --file "$W/original.pdf"
python3 -B "$R" read --work "$W" --file "$W/original.pdf" --page 1
python3 -B "$R" audit --work "$W"
python3 -B "$R" build --work "$W"
```

collect 和 resume 自动登记原件，另有附件才需手工 read。材料索引和回写规则见 [数据契约](data-model.md) 与 [日志](research-ledger.md)。逐页实读、分支研究及内容核验按 SKILL.md 后续步骤执行。PDF 文本提取和导出页图可用 Poppler 的 pdftotext、pdftoppm；缺失时用宿主阅读器。图片、扫描页和表格须回看原件。

`audit.json` 保留结构检查、严格研究审计和本次交付缺项。返回码 0 表示命令正常执行，采集分支仍须检查 status；1 表示资料或过程未满足本次构建要求；2 表示输入、环境或任务锁需处理。构建成功保存 `company-report.html`。状态、日志、访问能力、采集配置和原始响应保留在案件工作目录，交付前另选可分享的文件。

试运行合成资料用 `python3 -B "$S/scripts/build_report.py" "$S/assets/example-data.json" --out "$W/example-report.html"`。四视图位于同一个关系入口。独立图或指定首屏见 [关系视图](system-atlas.md)。

## 三、根据实际能力完成任务

**有完整工具**：完成调查、证据建模、HTML 构建和交互检查，交付可下载文件及关键发现。

**能读资料但当前无法联网**：处理用户提供的原始资料，保留各来源的日期，将需要刷新或缺少公开材料的具体问题记在研究日志。在交付说明中一次写明资料覆盖截止日；后续恢复检索时沿原数据增量更新。

**有文件与联网、没有 Python**：先完成证据和 JSON。若宿主有其他代码运行能力，按相同数据契约与随附模板构建并检查 HTML。脚本尚未运行的部分在交付状态中写清实际进度。

**只有对话能力**：按相同方法分析已提供的材料，输出可保存的结构化内容；对无法执行的检索、文件生成或交互检查记录具体状态。不要把未运行操作描述成已完成。

**没有浏览器**：仍可构建文件并执行结构和脚本检查。交付状态记录尚未完成的浏览器检查项目；后续补做时复用现有成稿。

**限定材料或阶段交付**：用户规定仅分析所给资料、要求中间稿，或已出现具体工具阻塞时，完成授权范围内可执行工作。照常运行结构检查与研究审计，把剩余分支和真实审计结果保存在独立日志。阶段报告用限定范围入口，请在标题或范围说明中一次注明材料范围与截至日。若完整调查中途因具体阻塞需要阶段稿，在独立副本保留 dossier、ledger、material-index 和材料目录，按 limited 开案，续查时仍回到原完整案件。完整研究的 ready_for_completion 保持实际状态，恢复资料或工具后从原队列继续。已取得公共原件若以内部来源锚链接，研究日志的 target 填可复查的真实文档或入口；读取本地文件与网上查询分别记录。

权限、登录、发布和联系第三方遵守当前用户授权及宿主约束。工具能力缺失时完成当前可执行部分，保持证据和交付状态真实。

## 四、每个调查独立建档

- 示例中的实体、网址、图片、金额与角色只承担教学用途；正式资料从当前任务的原始来源建立。
- 案例中的历史更正不构成其他用户或公司的历史；只有实际取得旧报告时才执行增量保留。
- 当前任务的原始材料、私人附件、账号标识和下载凭据留在该任务工作目录，避免混入可分享的技能包。
- 共享新报告时按用户要求处理非公开材料；公共事实仍保留来源与日期。

## 五、协作与模型选择

宿主允许多 agent 协作时，按当前问题和开放分支分工，共享主体 ID 与事实格式。每轮返回证据、阅读定位、新线索、未解问题和查询记录，由主 agent 合并、消歧并维护全局结论，再根据发现派发下一轮。模型、推理等级、预算、并发数使用当前用户配置；单 agent 顺序完成同一流程。上下文不足时保存小批工作单与队列，恢复后从高优先开放分支继续，保留已有深查结果。

## 检索增量验收

1. 先以相同预算分别运行普通词和定向词，保存查询词、返回记录、去页锚 URL、主机名和新增原件。站点、链接、公告编号、正文、文件与独立产生者各用不同分母。对手方按其证券代码取原件，核对报告期首尾和最近公告，同一公告多次出现只记一个编号。
2. 需要测试登录时，在授权客户端对同一平台、关键词、筛选、排序、统计窗、设备与页深运行两次，前后使用独立目录。以页面或官方连接器明确标志核对状态。不要退出用户原账号、索取凭据、伪填登录、将缺少连接当作站点零结果。若没有未登录样本，登录增量记为未测。可在当前登录态按下文另测复采稳定性。只在宿主内完成登录。
3. 每侧在 collection/access.json 的 tasks 下填写对应任务。后侧 login 改为 logged_in。receipt_sha256 对应各自 checkpoint.json 内 jobs[任务ID].attempts 最后一项 sha256，environment 用同一匿名环境名。验证标记为人工或宿主观测记录，不能由命令退出码推断。导入两侧均保留原始 query_context.arguments、page、route 和 captured_at。

```json
{"tasks":{"q":{"login":"logged_out","verified_by":"platform_ui","environment":"browser-A","sort":"default","time_window":"all","receipt_sha256":"各侧真实成功收据摘要"}}}
```

```bash
python3 -B "$S/scripts/compare_access.py" --before "$A/collection" --after "$B/collection" --task q
```

若后侧 ID 有别，传 --after-task。官方连接器观测可用 official_connector。返回 0 时按 sources、full_sources、bodies 查新增、丢失、保留、净变化和证据行号，人工合并转载并核对新指标。返回 1 表示不可比，2 表示输入异常，delta 为空。合成测试单独记录。缺项按同一清单更新，先完成其他可用路线。

### 站内可见性实测

原生桥接不可用时，先检查宿主授权浏览器是否可用。只在未登录时采集访客页，保留关键词、默认排序、首批加载范围和可见状态。经平台正常登录后按同条件复跑。当页面明确同时显示登录提示和空列表时，只记访客本页可见内容为零。网络错误、单独空白、加载中、验证码、拒绝访问均留空。抽查首条能否展开正文，分开统计内容编号、合并同题后的问题与文章、补入正文的新指标。禁止把浏览器登录写成命令行直连。

通过配套采集器的 import 导入两份脱敏 JSONL。每份包括一条 content_kind=visible_search_page 的 metadata 记录和每个可见内容的独立记录。页面记录要有 excerpt、citation_locator、metrics.visible_count 及 query_context.surface_status（visible 或访客 empty_with_login）。每行用同一个 route，query_context 写明 login、capture（两侧一致的筛选与深度）、arguments、page 和 task_id。内容用 answer、article、post、video、note，保留原始 source_id。只收录标题链接的记录按 metadata 标记。时间若为整理入库时刻，显式标注，留存访客先于登录的原始观察顺序。按上方命令比较，scope=visible_content_only 时仅报告可见增量，页面行不计为来源。导入、页面登录、原生桥接三项分别验收。

### 已登录复采

在同一账号、设备和登录态下，用相同查询、排序、筛选、统计窗与页深先后独立采集两轮。各自记录真实观察时间，分别绑定成功收据，两份 `access.json` 均填 `logged_in`。保持原账号在线。

```bash
python3 -B "$S/scripts/compare_access.py" --repeat-login --before "$A/collection" --after "$B/collection" --task q
```

读取 `mode=repeat_login` 的 `stability`，单列复采结果，`delta` 始终为空。核验失败时 `stability` 也为空，按 `reasons` 查缺项。按组报告两轮共有数 `retained`、并集数 `union` 和相似度 `jaccard`（共有数除以并集数，并集为空时留空）。`added_lines` 与 `lost_lines` 分别定位仅第二轮、仅第一轮出现的证据。两轮差异不计入登录增量。

知乎可见条目按内容类型和编号统计 `sources`。另以 `topics` 合并同题回答，专栏文章逐篇独计。保留原始 `/question/问题ID/answer/回答ID` 链接，短链接可在 `query_context.question_id` 填写核实的数字编号。任一回答缺少可核实的问题编号时暂停统计 `topics`，其余指标照常计算。编号与标准链接冲突时核对原记录。
