# 从空白任务到可交付版本

从[1 选范围](#scope)到[2 检索](#launch)、[3 补缺或恢复](#resume)、[4 核算](#export)、[5 交付](#release)。已有检索库先读第 3 步。用 Python 3.10 以上、带 JSON 函数的 SQLite 和 IANA 时区，含插图时另需 Pillow。命令在技能根目录执行。先把 `W` 设为任务工作区的绝对路径，把 `WORKER` 设为实际执行者代号。技能目录只读。私有原件、临时文件和报告成品分开放。

<a id="scope"></a>
## 1　用一张任务单锁定范围

新研究先完成入口中的需求对话。记录用户说过的行业、市场、时间、决策、任务范围与去重实读篇数。标清哪些条件由用户指定、哪些由用户授权后采用建议值。只追问缺失项，在回答前不启动采集。复用已确认计划时只补变化项。

| 写到工作区的任务单 | 开采前完成 |
|---|---|
| 决策 | 谁何时在 A 与 B 之间选择。主结果、成本、最先核的产品、会改选的观察 |
| 研究规模 | 逐字保留用户的数量与范围。依入口表选 `scope` 和 `plan.mode`。写 `article_target`、`target_basis`、目标渠道、市场和分层对象数。区域榜和角色卡随站逐一列出 |
| 时间 | 用带偏移的时间戳。`period_start` 含，`period_end` 不含。`as_of` 记录可用信息截止。必要时另列采集截止 `collected_until`。未给时区时优先任务所在地，其次主市场，仍不明用 UTC，说明一次 |
| 样本资格 | 预定正文类型、首发窗口、可读条件、相关性、同稿规则与排除项。预定对象、平台、创意、评论等各自的 ID、名录和目标 |
| 人员与交付 | 模型和协作权限、实际分工，八栏目或指定视图，研究版、公开版、是否发布及受众 |

沿用原项目团队规格时，至少安排 15 位获准的独立子智能体。用户另有安排时按当次要求。按可用并发分批。逐人留任务、范围、产物、最后完成点与复核结果。登记实际人数、任务数、有效交付数。按用户指定模型和推理等级执行。人员受限时继续可做的部分，保留差额。单人执行另走一次反向复算。

**先看任务范围。** “做日本上周产业周报”走 full。“比较日本与巴西的退款摩擦，决定先改哪一步”走开放定向。“只核这份条款何时生效”走限定。用户给的 20 个产品若还要查整个赛道，就把清单设为必查子集。篇幅、排版或截稿时间改变时保留原采集规格。只有给定文件且无需搜集外部信息时直接按[证据契约](evidence.md)建主账，跳到第 4 步的证据审计。

**再定首发窗。** 核任务要求的是“本周新发多少篇”还是“为本周决策通读多少篇”。按[分窗示例](evidence.md#window)锁定报告期、正文入计窗和每条查询的时段。总目标、各市场的当期缺口分开验收。期后复查只更新更正与兑现情况。

<a id="launch"></a>
## 2　把计划变成真实动作

按[检索策略](collection.md)和[队列操作](search-engine.md)填 `config.json`。从[示例](../assets/search.example.json)起步时替换演示数据和正文目标，真实任务设 `demo=false`。示例是开放定向研究。新任务按下列三项自查，再初始化一次。

1. 从[选图表](visual.md#选图表)抄下必取读数和图位。按“栏目、决策问题、市场、当地语言、重点产品、渠道、时间窗、所需原件、目标与反例”逐行列计划。路线的 `section` 用报告栏目键。总览从其他栏核准的读数与判断提炼。限定任务只排所需视图。
2. 每个重点市场用本地原词起一行，支持多语的再加行。多个别名首轮含 `{alias}`，多产品每条式子含 `{alias}` 或 `{product}`。全品类统查另用当地类目作对象。核展开后的实际查询原句与本地用法。不同路线 ID 各自验 `minimum`，移除重复劳动前保留更严格的要求。
3. 优先查头部、当地强者、同窗对照。为关键判断排 `counter` 查反例，留 `recheck` 在截稿前执行。把比较期与本期分窗。全景逐市场核[六站及地区适用性](social-playbook.md#s1)，再从注册表补本地渠道。用户明确排除的市场与平台在首次领取前登记。

~~~bash
mkdir -p "$W"
python3 -B scripts/search_pipeline.py init "$W/research.db" "$W/config.json"
python3 -B scripts/search_pipeline.py status "$W/research.db" --out "$W/status.json"
~~~

初始化、领取、入库和扩词返回 0 各表示这一步成功。首次 `status` 通常返回 2，表示仍须采集。全景有用户明示排除，先按[渠道适用范围](search-engine.md#全景的渠道适用范围)办理 `exception`，用 `--task-source` 绑定原始任务文本。官方服务可能不适用时，先查生效与恢复时间、当地替代原帖，再决定该站路线。按[平台命令](social-playbook.md#s2)逐个已登记语种用 `social` 起草、改写并用 `expand --extra` 追加缺少的渠道。若已有对应路线，直接执行。

| 当前条件 | 下一步 |
|---|---|
| 宿主提供匹配的网页搜索和命令执行工具，材料可公开查询并可留存 | 按[网页执行器](search-engine.md#实际检索和打开原页)运行。它自行领取并导入 `search` 与 `fetch`，核候选主机后取件。跳过手工领同一任务 |
| 原生平台、官方导出、文档、专业库或其他可用工具 | 手工执行 `lease`，按[标准回执](search-engine.md#标准回执)实际查询，以 `ingest` 交回检索页。再把命令中的 `search` 换成 `fetch`，逐件取正文，交回新批。批量接口另查[取件对账](collection.md#batch) |
| 上述任一路线取件后 | 把类别换成 `read`。按[阅读步骤](search-engine.md#阅读)用 `show` 展开到尾，核附表及分页。逐件留结论、范围和定位。核一条主例、一条反例及一件排除项后再扩采 |

以下是手工分批的命令。领取后先真实执行，再按本批结果写回执。每批更换文件名。

~~~bash
python3 -B scripts/search_pipeline.py lease "$W/research.db" --kind search --worker "$WORKER" --batch 3 > "$W/jobs-001.jsonl"
# 逐项执行并填写 results-001.jsonl 后再运行下一行
python3 -B scripts/search_pipeline.py ingest "$W/research.db" "$W/results-001.jsonl"
~~~

本地队列只记录工作。没有检索工具时，检查现有授权导出、可用连接器或用户给定的原件。查询生成量、自动下载量、模型对标题的判断均不计通读。

<a id="resume"></a>
## 3　每批决定下一步

~~~bash
python3 -B scripts/search_pipeline.py status "$W/research.db" --out "$W/status.json" --trace "$W/pages.jsonl"
~~~

已有 `extra.json` 时追加 `--base "$W/extra.json"`，让对象与判断一同验收。先看标准输出的 `next_step`。文件里的 `next_jobs` 是待办节选，`next` 是各格改写建议。核 `issues` 全表、`failures`、`checks` 和 `pending`。每批记上次确认量、本批新增、撤回、最新有效量／目标与下一步。先处理会影响决策的缺口。

| 观察到的状态 | 执行动作 | 何时离开 |
|---|---|---|
| `queries.partial`、`failed`、`blocked`，或有待领任务 | 核真实末页。中间空页带游标就继续。失败、阻断查原任务号，修复或获准后用 `reopen` 再领。仍受限时保留缺口并另取独立原件 | 逐页和逐查询核完。首屏有效仍需交齐后页 |
| 未读、正文截断、局部核查 | 用 `show` 查原件与任务号。未采纳片段且无有效阅读租约时，对原取件任务执行 `reopen DB FETCH_ID --reason BASIS`，再领 `fetch`。已采纳的局部读数另以相同原址和新 `version` 建快照 | 逐件核附件和末页。未读完只记局部。旧版与新版同稿归并 |
| 缺市场、主要产品、当地语、渠道或反例 | 对照原计划查 `coverage`。用 `expand` 启用缺格改写，或 `expand --extra` 换独立来源。发现新产品先按已登记市场和语言新增对象与路线，核实查询命中该原件再归属 | 每个必查格实核，对应原件与实际问题一致。对照原问题反查计划漏项 |
| `funnel.remaining` 仍大于 0 | 查近稿、短件、未匹配项和首发窗。按[新增率与工时](collection.md#size)估下一批。复见作品只记覆盖 | `confirmed_distinct` 达标，总量、分层、对象和指定主帖分别过关 |
| `checks` 待办或同稿可疑 | 用 `sample` 取抽查，`show` 复核原文。雷同读后记录、替换序号的模板整簇查。独立成文才按每篇原件 ID 记 `differences` 再交 `check`，错误或同稿先撤回更正 | 结清抽查。标题、摘要、换号复述退出分母 |
| 关键判断有冲突或数据将修订 | 取方法页、旧版本、异议、后续执行证据。复跑受影响的表、图和结论 | 决策可据共同证据作出，或改做明确的验证动作 |
| 截稿 | 回查前三判断、榜首、更正、活动截止和改变行动的异常。冻结原件与版本 | 通过第 4、5 步，或按缺口交付已核部分 |

**发现新对手或新称呼。** 先查是不是同一主体。在原市场与原语种下，照[可执行样例](search-engine.md#追加新对手与本地别名)写 `followup.json`。同时填 `reason`、`markets` 和 `routes`。新对手另立产品键，原产品改称呼保留原键和层级，按当地原文补 `aliases`。新模板用 `{alias}`。

~~~bash
python3 -B scripts/search_pipeline.py expand "$W/research.db" --extra "$W/followup.json"
python3 -B scripts/search_pipeline.py status "$W/research.db" --out "$W/status.json"
~~~

核 `activated` 新增任务号。原样重交应为零。核原计划与目标未变，再领新任务回查原件，核 `unmapped_ids` 和 `reuse`。以后给新对手加词或改社媒草案，仍须在该次增补里带上这些 `markets`。优先核对这次加入的产品能否改写头部榜或主要判断。

**渠道条件变化。** 每批对照[平台适用性](social-playbook.md#s1)。依据撤回或复核失效，重开该格。改判官方适用性用[撤销命令](search-engine.md#全景的渠道适用范围) `withdraw`，追加该站正式路线会使旧官方例外标为 `superseded`。继续验原作。用户改变排除范围时另开任务版本。

**中断恢复。** 先核最新要求并读原库状态。对照已写入的批号、任务 ID、最后成功页和未提交回执，按队列操作处理租约。交界页比对首尾对象和排序，动态榜重排就另开快照。先处理待审和未提交的工作，避免重领整库。跨人交接时只合并已核任务。

**市场、语种、窗口或用户范围改变。** 保留旧任务原文、配置、原件与两份审计。用 SQLite 的 `Connection.backup` 留下原库一致快照。记新旧版本、变化依据与时间。新范围另建目录和数据库。按[跨版本规则](evidence.md#跨版本复核)重查旧件。只追加原市场、原语种下的对手或别名时仍沿用原库。

**换执行者或压缩上下文时。** 只交一张短表。第一行留任务版本、截止、已确认数／目标、待查和撤回。每条关键判断留原件 ID 与位置、变动值、反证、能改判的条件。末行留上次成功批号、断点、尚未提交的回执和下一步。原件留在获准工作区。接手先读真实库状态，复开一条主例、一条相反原件与交界页，核对版本再续。复查未返回的旧网址先标待核，查撤回公告或替代原址后再改判断。

**原表修订时。** 从旧原件 ID 沿“使用它的指标 → 引用指标的判断 → 对应图位与动作”查受影响项。保留旧期版本，重算、重审和重绘，再从图位反查到新表。原件有更新但读数未变也要核定义与覆盖范围。参见 [结构化工作笔记](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents)和 [W3C 来源关系](https://www.w3.org/TR/prov-o/)。

<a id="export"></a>
## 4　导出并核算

从已核资料 ID 建 `extra.json`。只放 `objects`、`metrics`、`creatives`、`claims` 四个数组。无读数的表用空数组。开放研究要在 `claims` 写出至少一项有已核依据的决策判断。对象和判断必须能追到本期有效原件。按[证据契约](evidence.md)填字段，按[交叉质询](debate.md)核因果和预测。

~~~bash
python3 -B scripts/search_pipeline.py export "$W/research.db" --base "$W/extra.json" --out "$W/ledger.json" --audit "$W/search-audit.json" --trace "$W/pages.jsonl"
python3 -B scripts/evidence.py "$W/ledger.json" --out "$W/audit.json"
~~~

单条运行并检查返回码。数据、版本或参数有错时先修源头再跑。审计结果为 `shortfall` 且返回 2 才按缺口补采。0 后还要处理待审项和人工验收。核对两个审计的输入指纹、入计作品数、目标、缺数与已核原件数。手改主账、复用旧审计或将旧检索状态当导出审计都会使证据链失效。

<a id="release"></a>
## 5　制图、交付或续采

正式周报走[八栏标准](edition.md)与[签发流程](atlas.md)。使用同版 issue.json、ledger.json、audit.json 和 search-audit.json，默认返回单个成品 HTML。明确要求网站包、源码、原稿或编辑素材时，使用[交接命令](atlas.md#网站与原稿交接)另行打包。若已有带原文的原生批次，执行批次审计。队列模式沿用上节的两项审计。行业案例一律保留原目标。

下列为旧研究区的内部构建命令，适合回查历史文件。按[图文交付](visual.md)填 `report.json`，同目录放 `ledger.json` 和获准图片。首次交付用新的空目录。后续更新另设版本。只使用给定文件直接建账的路线省去 `--search-audit`。公开阅读版按需追加 `--public` 并改用另一个空目录。

~~~bash
python3 -B scripts/style_audit.py "$W/prose.md" --out "$W/style.json"
python3 -B scripts/render_report.py "$W/report.json" --audit "$W/audit.json" --search-audit "$W/search-audit.json" --out "$W/research"
~~~

| 最终状态 | 处置 |
|---|---|
| 有结构、引用、计算错误或泄露风险 | 暂停受影响判断或公开版，修复并复验 |
| 返回 2、仍有待审项、约定数量或渠道未达 | 继续补可补的项。遇权限、原件缺失或任务硬性截止时，只交已核部分，并给出“实际数／目标、影响、恢复位置”。保留草稿标识 |
| 所有适用脚本通过，数量与分层满足，人工复核通过 | 按[交付核查](quality-gates.md)验两版差异、图数、桌面、窄屏和打印，封存版本与下次复查表。发布另核真实 URL 和受众 |

**封存前暂停写入。** 用 SQLite 的 `Connection.backup` 复制工作库到独立目录。关闭备份连接，在副本运行 `PRAGMA integrity_check`，结果须为 `ok`。复查副本的确认数、缺数和待办与原库一致。关完连接，只对备份库和指定交付文件计算指纹。临时的 `-wal` 与 `-shm` 排除在清单外。保留原工作库及日志。

用户只要试跑时可执行一批，保留真实缺数。未完成时下一批从原库继续。发布、匿名访问、实机交互或打印没有执行的分别标待核。
