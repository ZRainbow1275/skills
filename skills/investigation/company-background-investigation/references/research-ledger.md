# 分支队列与研究验收

完整调查先按[逐案硬门槛](coverage.md)登记。采集量、原件数、分支通过和平台登录分别统计。正式验收看 investigation_run.py audit 的 full_research_ready。

目录：启动、顶层字段、分支卡、阅读和来源家族、轮次与收口、增量和纠错、程序入口。

## 1. 启动

在调查工作目录维护两份 UTF-8 JSON。公开的 `dossier.json` 存主张、来源、主体、关系和读者正文。独立的 `research-ledger.json` 存查询、候选对象、反证和调查进度。把已核实的答案写入公开资料，研究日志单独留存。

```bash
python3 "<skill-dir>/scripts/research_workbench.py" init --root-id co-root --ledger research-ledger.json
python3 "<skill-dir>/scripts/research_workbench.py" audit --dossier dossier.json --ledger research-ledger.json --json
python3 "<skill-dir>/scripts/research_workbench.py" audit --dossier dossier.json --ledger research-ledger.json --strict --json
```

已有可读数据时，用 `init --dossier dossier.json --ledger research-ledger.json` 替代第一行。它从根、核心主体与直接治理关系生成待查分支，保留已有 ID。登记号、名单、股东边和旧稿内容需要按本次实际阅读情况逐项查证。局部更新加 `--mode update`。已有同名文件会中止初始化，续查直接打开原日志即可。

日常按“读来源、记具名对象和角色、派出子分支、回填主张、重排优先级”的顺序执行。每次真实查询仅登记一次，同一记录可被多个分支、面向及问题复用。

## 2. 顶层字段

| 字段 | 填写与检查 |
| --- | --- |
| `ledger_version`、`mode`、`root_id` | 版本为整数 1；模式为 `full` 或 `update`；根 ID 等于公开数据的 `meta.root_id`。 |
| `scope`、`required_entity_ids`、`question_ids` | 写明决策目的和本次实际研究范围。已在公开数据建档的用户点名或决定性主体列入 required_entity_ids，并独立建分支。尚在消歧的姓名先用有来路的 P0/P1 分支记录。完整研究默认至少八问，列入实际设定的每一道问题；更新列出本次触及的已有问题 ID。 |
| `question_structure_override` | 仅在完整调查中，用户明确指定其他问答结构时手工填写。例如 `{"count":6,"user_instruction":"采购委员会要求按附件中的六个问题逐一回答","reason":"报告逐题对应该委员会的六项采购决定"}`。count 为明确采用的正整数题数，须与报告实际题数一致。user_instruction 记用户原话或可核对的指令要点，可另附 `instruction_locator` 指向任务消息或附件条目。这条结构依据留在内部日志。初始化不根据已有问题数量生成覆盖记录。 |
| `directions` | 固定八键 `identity, capital, people, related_entities, products, business_finance, team, public_records`，对应主体、资本、人物、关联法人、产品、经营财务、团队、公开争议。 |
| `branches`、`attempts`、`rounds`、`corrections` | 分别保存分支、真实查询/阅读、轮次、用户更正。通过稳定 ID 引用。 |
| `baseline` | 更新模式填写 `{reference, as_of}`，对应实际可打开的旧版本及其原资料截至日。 |

每条方向使用 `{status, branch_ids, reason?}`。工作中写 `queued / active / blocked`。有相关已解分支时写 `covered`；有针对性的公开缺口时写 `public_gap`；业务本身无适用对象时写 `not_applicable` 和具体理由。更新中未触及的方向可写 `unchanged` 并说明范围。完整调查的 `identity` 须能指向已核根主体。方向、问答与档案沿用报告原有组织，读者端的八个入口、八问和十一档案继续从公开 dossier 渲染。

## 3. 从触发记录生成分支卡

| 字段 | 动作 |
| --- | --- |
| `id, parent_id, subject, kind` | 各分支 ID 唯一，根分支的父 ID 为 null。subject 写具体对象与工作，kind 取 company、person、product、capital、issue。主体跨两种职责时可另开资本或产品分支，共用已取得的来源。 |
| `subject_id?, anchor_id, path[]` | 已建公开主体时写 subject_id；未确认候选用文字，显式填 `subject_id: null`。anchor_id 取最近已核节点，path 写从根顺序可达该锚点的公开关系 ID。导航可逆向读边，原图保留事实箭头。根路径是空数组。历史边保留有效时期；候选/争议连接止于最近确认锚点。某主体的经营关系核实后更新终点和原始边。 |
| `question, question_ids, priority, priority_reason` | 写清要判定的事实、回到哪道公司问题和对决策的影响。P0/P1 优先处理，重要性取决于身份、归属、用户关注或冲突的后果，远端节点也可升为 P0/P1。 |
| `trigger_source_ids, attempt_ids, claim_ids` | 根可由用户任务触发。子分支须记可定位的来源或用户材料；阅读的 discoveries 可提供确切段落与角色。查询引用 attempts，结论引用 dossier.claims。 |
| `status, result / reason, reopen_when` | 已解写一句实际经营答案及主张。缺口、排除或不适用写清边界及依据。终点均写明确的重开事件，例如出现变更公告、产品 ID、受让人或原始附件。 |
| `facets` | 给下表对应的每一面向建记录。resolved 引用具体 claim_ids，必要时设 attempt_ids；省略时继承分支的相应 ID。各面向有不同支持范围时分别指定。public_gap 必须明确写该字段的 attempt_ids 和 reason。not_applicable 写实际业务理由，仍缺材料时按缺口处理。 |

| 卡型 | 必查面向键 |
| --- | --- |
| company | `identity_governance, owners_officers, related_entities, business_counterparties` |
| person | `root_role, other_holdings_offices, coactors, work_history` |
| product | `identifier_history, original_creator, developer_maker, rights_holder, operator, publisher_channel, payer_payee, root_work` |
| capital | `payer_recipient, vehicle_governance, instrument_stage, amount_basis, root_effect` |
| issue | 按具体合同、岗位、地域、纠错、司法或反证问题建卡，使用分支公共字段。 |

分支全状态为 `queued, active, blocked, resolved, public_gap, not_applicable, context, excluded`。处理 P0/P1 时，已解须有读过的来源及主张；排除或不适用须有实际读到的原文和理由。背景主体可使用 P2/P3。其待办若不影响本次完成，记录 `later_reason` 说明现阶段的决策范围，并填 `reopen_when`。更新模式可给沿用的旧根、锚点或既有字段 `unchanged`，写明 reason；分支另写 reopen_when。对本次触及的支路使用实际处置状态。

下例中的 ID 全为合成占位。法人有两个已确认股东时，分别从两份主体卡追查对外持股、任职与作品；同一人同时在两家公司任职时保留两条原始边。

```json
{
  "id": "B-P", "parent_id": "B0", "subject": "共同出资人的其他任职", "subject_id": "person-a",
  "anchor_id": "person-a", "path": ["R-owner"], "kind": "person", "priority": "P1",
  "priority_reason": "该人同时出现在交付方的管理名单，影响维护责任归属",
  "question": "其另一项职务如何连接到产品维护？", "question_ids": ["Q-related"],
  "trigger_source_ids": ["S-register"], "attempt_ids": ["A-reg", "A-contract"], "claim_ids": ["C-role"],
  "status": "active", "facets": {
    "root_role": {"status": "resolved", "claim_ids": ["C-role"]},
    "other_holdings_offices": {"status": "active"},
    "coactors": {"status": "queued"}, "work_history": {"status": "queued"}
  }
}
```

## 4. 记录查询、原文与新具名对象

每个 attempt 填 `id, route, origin_family, query, target, date, reading, result`。query 写实际用过的名称、登记号、产品 ID 等和意图；target 写可复查的页面、查询入口或明确目录；date 为实际日期 `YYYY-MM-DD`；result 写查到的字段、刚读到的矛盾或确切的受限状态。只记录实际执行的动作。

- route 取 `registry, regulator, filing, court, counterparty, author, employer, legal_terms, store, procurement, technical, archive, reporting, feedback, public_index, company, user`。它表示检索机制。origin_family 指该条内容实际的产生者及原件家族。镜像、转载和同一原稿的翻译归到同一来源家族。公司稿转发到商店或媒体时，仍归其原始产生方。另有独立产生的记录时按其实际字段和定位归档。
- reading 取 `original, reproduction, excerpt, no_hit, unavailable`。前三种须填 dossier 的 source_id、原文 locator 及 discoveries 数组。reproduction 还在该来源的 `origin_id` 链接原稿；original 表示实读完整原件或报道本身，自述、公司稿、媒体采访和用户信息的证据属性继续用 dossier 的来源及主张类型表达。摘要用于发现下一来源。完整阅读后的证据可支持对应主张，所用的 source_id 应在该主张的 source_ids 中。
- discoveries 逐项写 `{subject, role, entity_id?, disposition, branch_id? / reason?}`。每个影响判断的新人物、主体、产品或角色都新建或连接分支。disposition=branch 时，对端分支的 trigger_source_ids 须包含本次材料；context/excluded 时逐项写明保留为背景或排除的具体理由。实读后没有新增对象可填空数组。执行者复核原文中的名称、角色和转折。
- 对公开缺口保存两条针对同一字段、使用不同路线和不同独立来源家族的真实查询，记录各自入口与结果。举例，政府登记未列某项交易时，用受让人法律全称查询其监管申报。两篇转载、同一公告的镜像、重复搜索或仅有摘要不能作两条独立路线。若一份适用的权威原件已解决该问题，可直接 resolved。两个入口均受限时如实写访问受限，未检出的栏目写明范围和观察日。

```json
{
  "id": "A-reg", "route": "registry", "origin_family": "示例地区登记册",
  "query": "样例法人登记号 EX-01 的历史股东和董事", "target": "https://example.invalid/registry/EX-01",
  "date": "2002-01-01", "reading": "original", "source_id": "S-register", "locator": "股东表第2行",
  "result": "姓名和任职出现在同一份有日期的名册中",
  "discoveries": [{"subject": "共同出资人甲", "role": "股东及董事", "entity_id": "person-a",
                   "disposition": "branch", "branch_id": "B-P"}]
}
```

### 原件与核读的关联

使用统一入口时，start 已创建或恢复日志。不要再次 init。完整深查保持 mode=full。限定任务同样保留 mode=full 和真正尚未展开的分支、方向与轮次；限定的是交付范围。已有核定档案的局部更新用 mode=update 并附上真实旧稿。

- 本地或采集件实读后，在相应 attempt 加 `material_id`，取自 [material-index.json](data-model.md) 的 `items` 键。可加 `record_id` 指向对应的 `collection/evidence.jsonl` 行。原件有多份时明确选取实际核读的一份。target 保留可复查的公开地址或文件相对路径。
- 机读 PDF 还须复核重要表格和姓名。扫描 PDF 另填 `"read_method":"vision","pages":[1,5]`，页码按物理页从 1 开始，locator 写明印刷页及段落。未看原页图时留在待读队列。图片原件同样填写 vision。
- 在浏览器、授权连接器或宿主原文阅读器内实际打开的材料可填 `"read_method":"browser"`、`"connector"` 或 `"host"`。给出可复查的原文 target 与 locator。以同一页的目录和正文分别登记时，用真实核读的 material_id 对应正文。摘要用 excerpt，登录墙或空壳用 unavailable。
- 一份原件的机器提取文本、镜像和不同站点转呈归同一来源家族。按文件 SHA-256 和 material_id 对账。原件与转载确需各自保存来源时设置 origin_id。不要把接入命令或站点当作原件发布者。
- 限定任务的 `question_ids` 覆盖每一道实际发表的问题，至少有一个分支以 `attempt_ids` 将每题接到已读材料和 `claim_ids`。完整研究之外的未决面向仍用 active、queued、blocked。公开 `claims[].source_ids` 所列的每一份新依据都有实读记录。用户明确变更八入口或十一档案时，另填 `report_structure_override` 的 `user_instruction`、`reason`；核心问题另按上文 `question_structure_override` 处理。

## 5. 轮次与收口

每轮填写 `{phase, branch_ids, attempt_ids, result}`，反证轮另填 `alternative`，说明具体的另一种解释。完整调查依序进行 `discovery → expansion → countercheck`，可重复执行。更新从 expansion 开始；出现新的关键身份、法域、产品、来源或冲突时重新展开。每轮记录所列分支实际新增的查询或原文阅读，反证轮可用同一份权威原件的不同字段核对竞争解释。

完整调查逐项查看每名直接治理主体及核心节点的去向。用 `parent_id` 看同辈分支，用原文 discoveries 查遗漏的下游。核心问题在公开 `questions[].answer` 给出具体答案，`claim_ids` 可以位于问题或其 evidence 条目；只给出处列表的旧题在本次触及时补齐。已读来源能回到适用的分支、主张和关系。公开缺口可用已取得材料的事实说明边界，具体尝试留在日志中。

进度审计的 `errors` 指断裂引用、错误收口等真实问题；`open_items` 指未完成的重要调查工作。结果的 `ready_for_completion` 仅表示研究过程记录已满足收口契约；strict 模式任一类有项目即返回非零。diagnostics 显示支路、尝试和记录的来源家族数量，逐项读原文仍负责身份判断、来源独立性、业务解释和新对象提取。

## 6. 更新与用户更正

更新先标识旧稿的版本与截至日，只对本次触及的问题及其影响面做证据复查。沿用的旧路径可通过已登记关系连接。新的及本次更改的每一跳回看原文；原有栏目、稳定 ID、历史与观察日期按增量规范保存。

每条更正用 `{id, kind, source_id, branch_id, claim_ids, result, reviewed}`。kind 取 `addition, change, error`，source_id 进入对应分支的 trigger_source_ids，替代主张由其实际来源支持。reviewed 填实查过的 `overview, profiles, network, questions, timeline, search_export` 六处，包含相应图例、搜索数据、打印与导出。change 和 error 补充 `obsolete_claim_ids`、`obsolete_relationship_ids` 或 `stale_phrases`。stale_phrases 写可精确查找的完整旧断言，避免把人名、通用职称当搜索串。真实历史任期可在 change 下保留历史状态或结束时间；错误归属清理读者可见表述，并在版本资料记载原因。

## 7. 程序入口与兼容

`init_ledger(dossier=None, *, root_id=None, mode="full")` 返回尚待实际调查的字典。CLI 初始化使用排他创建，保护已有文件。

`audit_research(dossier, ledger, *, strict=False)` 返回 `ok, ready_for_completion, errors, open_items, diagnostics, manual_review`。每个问题含 code、path 和 message。临时检查用普通模式。成稿前使用 strict，同时执行原 `validate_dossier.py` 的结构/引用/留存检查。命令退出值为 0（当前模式通过）、1（审计发现待处理问题）、2（文件/输入无法处理）。

`find_embedded_ledgers(dossier)` 返回混入公开数据的内部日志位置。构建时可使用 `build_report.py dossier.json --out report.html --research-ledger research-ledger.json`。旧成稿及纯排版工作按照已有资料结构运行。没有当时调查日志的旧报告可从能恢复的资料继续调查，保留原有出处与结论。

来源使用内部锚时，target 保留真实文档路径或具体查询入口；校验按独立原件、家族、路线与实际目标核对。限定材料的任务照实保留范围外待查项，按 runtime-adapters.md 生成阶段报告，并随内部工作记录保存当前审计。用户要求的范围已完成与完整研究仍有开放项可以同时记录。
