# 统一资料模型

目录：顶层对象；主体；关系；来源；主张；待核材料及金额对照；证据留存；事件与岗位；正文与档案；图片；时间与金额；增量更新。

## 顶层对象

一个 UTF-8 JSON 作为报告的唯一资料源。渲染器不另存股东表或人物名单。

研究过程另存 research-ledger.json，契约见 [research-ledger.md](research-ledger.md)。查询队列、未核身份、筛选理由、内部复核和纠错待办留在日志，不作为 dossier 顶层对象。公开主体、已支持关系、必要未知与引用从研究结果回填。构建器拒绝嵌入研究日志，独立日志随内部工作检查点保存。

```json
{
  "schema_version": 1,
  "meta": {
    "title": "目标公司｜深度背景调查", "subtitle": "人物、公司、资本与产品",
    "root_id": "co-root", "as_of": "2000-12-31", "summary": "公司判断",
    "core_ids": ["co-root"], "language": "zh-CN"
  },
  "entities": [], "relationships": [], "sources": [], "assets": [],
  "findings": [], "sections": [], "questions": [], "archives": [], "timeline": []
}
```

这里的日期仅示范格式。正式报告填写实际资料截至日；`assets/example-data.json` 的主体、事件、来源、图片与日期全部为虚构样本。

保留 `schema_version: 1` 和旧字段。新增的 `claims、evidence_manifest、events、role_assessment` 为兼容扩展，旧稿可逐步补充；新调查的重要判断使用主张记录。现有渲染字段 `sources[]` 继续保留，同时加入 `claim_ids[]` 连接证据细节。正文和图谱从统一记录生成，避免独立维护不同答案。

`meta.as_of` 是整份调查的资料截至日；可用 `meta.snapshot_at` 明确本次研究快照日，二者至少精确到日。`meta.generated_at` 记录成稿时间。各主张保留自己的统计/快照时点，报告日期覆盖不了的材料缺口按原样保存。

`meta.navigation` 可选，格式为 `[{"label":"先认识公司","target":"overview"}, ...]`，用于保留既有八个入口。target 指向实际 DOM id：overview、network、正文 section 的原始 id、questions、archives、timeline、sources。未设置时由渲染器生成目录。正式默认八入口可依次指向 overview、人员正文、network、业务正文、案例正文、团队正文、questions、archives；时间线和来源继续在完整资料中阅读。正文 section.id 不使用 overview、network、questions、archives、timeline、sources 六个保留 ID。

## 主体 entities

必填 `id, name, type, summary, sources`。type 取 `company, person, product, brand, investor, institution`。品牌、法律主体、产品、商店发行账号的运营公司分别建档；同名候选身份保留独立 ID。

可选：`short_name, aliases[], role, cluster, status, fields[], facts[], career[], sections[], image_ids[], importance`。

- `fields[]`：`{label, value, sources[]}`，用于信用代码、司法辖区、资本等。
- `facts[]`：`{text, sources[], date?, status?}`。
- `career[]`：`{date, title, text, sources[]}`。
- `sections[]`：`{title, text, sources[], image_ids[]}`，用于具体工作、产品角色、案例和争议。
- `status`：`current, historical, candidate`；自述、转述等细分来源属性放到事实和来源记录。
- 产品 metrics 放在 fields 或 sections 中，写全单位、市场、统计周期和观察日。
- 实际控制判断写在有来源的事实或分析中；持股边仍按登记的方向与比例记录。

## 关系 relationships

每条记录必填 `id, from, to, type, label, sources`。多来源、有效日期、现行或拟议阶段以及可选的 `meta.atlas` 见 [四视图说明](system-atlas.md)。两个主体之间允许多条事实；图上的主体配对数量按无序两端去重，事实数量按关系记录计数。

可选：`detail, date, valid_from, valid_to, status, percent, amount, currency, unit, nature, disputed, claim_ids[], event_id`。

- type 建议：`ownership, investment, employment, partnership, creation, operation, publishing, client, domain, historical, candidate`。
- `nature` 用于图形样式，取 `capital` 或 `business`。持股方向：股东 → 公司；任职：人 → 公司；发行：发行公司 → 产品。
- `percent` 为 0–100 的数值，金额与币种另存。认缴、实缴分别建事实；完整股东快照需记录日期和覆盖状态。
- `status` 可为 `current, historical, candidate, disputed`。候选/争议边单独着色，默认核心网络不通过这类边推导确认路径。
- `sources` 至少有一条具体出处。分析性连接使用 `type: candidate` 并写明推理依据；把无出处的待查线索留在调查日志。
- `summary/text/detail/answer` 是直接展示给读者的字段，只写事实、必要未知及经营解释。去重说明、为何修改数据、核验动作和开发过程放到内部日志或 revision，不进入这些字段。
- 路径使用可双向遍历的邻接关系寻找，但展示时恢复每条原始边的箭头、标签与状态。关系路径用于解释连接，控制链只沿已支持的持股/控制边计算。

## 来源 sources

必填 `id, title, url, kind, observed_at`。可选 `publisher, published_at, accessed_at, locator, excerpt, origin_id, status, web_ref`。

- kind 取 `official, registry, first_party, store, court, media, forum, user, archive, analysis`。
- URL 用原始 HTTPS 地址；用户补充使用 `#source-U001` 这样的内部锚点，并在 title 或 excerpt 写清转述内容。
- locator 写页码、附件行号、商店 ID、版本号、表格工作表或具体段落。
- 同一稿件的转载用 `origin_id` 连接，核验独立性时按原始来源计数。同一网页所引的不同字段可以有不同产生来源；研究日志按具体读取内容记录来源家族。来源 URL 数、发布机构数、来源类别数与独立支持材料数分别理解。
- published_at 是材料发布日期，observed_at 是实际访问日；事实发生/生效和统计时点写在主张本身。可选 accessed_at 与同一访问记录的 observed_at 保持一致。
- 状态异常在一条来源记录中记清，如 `unavailable, excerpt_only, superseded`，保留已存快照出处。
- HTML 内链接到完整来源索引，索引保留原始 URL；聊天说明使用宿主可解析的引用机制或原始 URL。
- `web_ref` 仅为当前会话引用与内部核对使用；用户页面呈现来源标题、原始 URL 和定位。

## 主张 claims

每条主张只表达一个可核验事项或一个明确分析。重要权益、金额、当前角色、产品工作、岗位判断与首页结论建立记录：

| 字段 | 约定 |
| --- | --- |
| `id, text` | 稳定 ID 与直接陈述 |
| `kind` | `fact、company_statement、user_report、analysis`；与来源种类独立 |
| `entity_ids[], source_ids[]` | 涉及主体和实际支持来源；均使用已有 ID |
| `locator` | 页/表/行/段/版本等原文位置；多来源时用来源 ID 对应定位 |
| `published_at` | 主要支持材料的发布日期；多来源分别在 evidence 中记录 |
| `effective_at` | 事实发生或法律/业务生效时点；有效区间另用 valid_from/valid_to |
| `as_of` | 该事实的统计或快照时点，例如期末余额日或股东快照日 |
| `accessed_at` | 本次实际读取支持材料的日期；多来源时为本轮最晚实际访问日 |

以上字段在新建主张中齐备。`published_at、effective_at、as_of` 允许 `null`，并保留原文精度：`YYYY、YYYY-MM、YYYY-MM-DD` 或 ISO 时间戳。`accessed_at` 至少精确到日。发生、统计和发表日期均从相应材料取得，访问日单独填写。

可选字段：

- `status`：`current、historical、candidate、disputed`。公司自述通过 kind 表达；状态单独描述时间或待核情况。
- `evidence[]`：`{source_id, locator, published_at, accessed_at, snapshot_id?}`。多来源、多版本或不同支持范围时逐条填写前四项；snapshot_id 指向 evidence_manifest。
- `scope`：按需要记录 `jurisdiction、entity_scope、market、platform、period、metric_definition、unit`，保留实际口径。
- `input_claim_ids[], reasoning`：分析所依赖的主张与推理/公式；区分实测输入和情景假设。
- `uncertainty`：该主张真正影响理解的未知或分歧；同一项只维护一次，可由正文引用。
- `valid_from, valid_to, event_id`：有效区间及关联事件。用户报告的直接观察/转述属性可写入 `scope.report_basis`。

`fact` 表达来源直接支持的事项；公司自报业绩、预测和目标按 `company_statement` 呈现。涉及争议时，明确主张的是事件事实、某方提出的说法还是调查分析。公开文件中有一项说法，可记录“该方在何时作此陈述”，其内容另按证据核验。

以下只示范字段，不作为实际调查证据：

```json
{
  "id": "C001", "text": "公司甲在该期末持有公司乙24%的股份。",
  "kind": "fact", "entity_ids": ["co-a", "co-b"], "source_ids": ["S001"],
  "locator": "股东表第3行", "published_at": null,
  "effective_at": null, "as_of": "2000-12-31", "accessed_at": "2001-01-15",
  "evidence": [{"source_id": "S001", "locator": "股东表第3行",
    "published_at": null, "accessed_at": "2001-01-15", "snapshot_id": "E001"}],
  "status": "historical"
}
```

`claim_ids[]` 可放在 entities 的 facts/fields/career/sections、relationships、findings、正文 blocks/steps、questions/evidence、archives/blocks 和 timeline 中。各处的 sources 保持与相应主张的支持范围一致。保持可读日期和关键口径在正文中出现，细节由主张入口展开。

## 从待核材料到可发表结论

入口 `collect`、`resume` 自动导入采集端的 `evidence.jsonl` 和 `materials.json`，复算文件字节与 SHA-256。其他获授权的文件用 `read --work "$W" --file 原件`。仅见摘要时加 `--content-scope snippet`，片段用 partial，目录用 metadata，图文识别结果用 ocr。另可加 `--url` 保存可公开的 HTTPS 原始地址。

| 输入/状态 | 核读动作 | 记录位置 |
| --- | --- | --- |
| 原始目录、搜索片段、空壳和不完整分段 | 跟进原始详情与附件。核对发行方、编号、页次和附件，待正文齐全后阅读 | `material-index.json` 的 `items` 按字节去重。看 `origins[].route`，metadata_only、summary_only、empty_shell、partial、blocked 只作线索 |
| 阅读文本、结构化表格、需专用阅读器的原件 | read、inspect_fields、open_original 都是下一步动作。打开对应 path，核对正文、表格与原始字段。接口的 full 仍须核对同一份披露原件 | `derived` 保存提取文本、页图及哈希。机器文本用换页符分隔。派生件不充当原件 |
| vision、read_and_vision | 逐页检查扫描件或混排文档。可将原件 path 传 `read --file` 并追加 `--page 1 --page 5` 生成相应页图，实际看图后填写页码和原文定位 | `vision_pages` 列出疑似缺少文本的页。核读结果写入 [研究日志](research-ledger.md) 的 attempts |
| 研究者核定的内容 | 选定 `items` 里的 M-… 材料 ID，写入实际阅读的 attempt.material_id。用公开来源 ID、主张 ID、关系 ID 回填 dossier。对手方查证和镜像共享的同一原件按产生方归档 | 对可分享文件，从 items 复制 path、sha256、bytes，另填下文规定的来源、形态和日期。私有件仅公开获授权的出处及必要定位 |

采集记录的 record_id 用来回查某条采集结果，source_id 可能是平台公告号。二者与本报告的 sources[].id 独立。connector_export、cli_stdout 与 api_response 等是传递记录。归档公开版本时，完整 PDF 对应 original_file，正文提取件对应 extracted_text，网页快照用 web_snapshot，只有线索时记录实际状态。每个原件和派生件均用真实文件字节计算哈希。公开资料只放相对于案件目录的可分享路径。

### 空值与舍入

`read --work "$W" --fields 对照.json` 接收数组，结果在 `field-checks/`。每项填 name，选填原始值 raw、投影值 projected 和同口径的披露值 reported。对照金额时三个数字都用十进制字符串，scale 为一单位披露值折合的原始单位数。

```json
[{"name":"评论数","projected":0},{"name":"证券代码","raw":"000012"},{"name":"合同价款","raw":"12345.67","reported":"1.23","scale":"10000"}]
```

保留原始列与多重分类。缺字段、空值或横线归为 unknown 语义，normalized 用 null，原件明确写的零仍为零。示例将元折为万元，按 1.23 末位精度四舍五入。结果区分 equal、rounding、different、unknown，并保留原单位差额。先由研究者确认币种、主体、统计时点和业务阶段可比；原文有其他舍入规则时按原文复算。

## 证据留存 evidence_manifest

为每个实际留存文件或明确的获取结果建档。一个来源可有多个时点和表示形式；原件与派生件分别建记录。

| 字段 | 约定 |
| --- | --- |
| `id, source_id` | 留存记录 ID 与对应来源 ID |
| `representation` | `original_file、web_snapshot、screenshot、extracted_text、excerpt` |
| `status` | `stored、unavailable、metadata_only` |
| `captured_at` | 实际保存或获取尝试时间，至少精确到日 |
| `path, sha256, bytes` | stored 必填：相对数据文件的真实路径、文件字节的64位十六进制 SHA-256、正整数字节数 |
| `origin_url, locator` | 可选；原始地址和取得部分的范围 |
| `parent_snapshot_id` | 可选；OCR、裁剪、转换或节选的直接上游留存记录 |
| `access_note, storage_uri` | 可选；具体取得状态和持久保存位置 |

`unavailable、metadata_only` 的 path/sha256/bytes 省略或为 null，并以 access_note 写清具体状态。只取得检索摘要或工具提取文本时，可把实际收到的内容保存为 excerpt/extracted_text 并计算该文件哈希；标明其表示形式和取得范围。原始页面或附件字节尚未取得时，其原件哈希保持空值。哈希用于检验文件字节一致性，来源身份和支持范围按证据核验。

文件保存后再从磁盘读取计算哈希和字节数；更新证据时新增快照记录，保留旧文件。相对 path 随调查数据一并保存，storage_uri 记录实际可用的持久位置。报告展示必要摘录与出处；完整附件、截图和提取文本由清单连接。

## 事件与岗位扩展

`events[]` 可用 `{id, title, entity_ids[], claim_ids[], date, stage, event_key?, text?}` 记录同一事件。event_key 保存案号、项目号、交易/产品标识等；date 是该阶段日期，stage 使用材料中的宣布、签约、生效、收款或处理阶段。正文与关系可用 event_id 连接。转载按同一事件汇聚，阶段变化保留各自主张。

`role_assessment` 可用 `{target_role, team?, location?, dimensions[]}`。每项 dimension 包含 `{id, title, answer, claim_ids[], sources[]}`；五维 ID 建议为 `actual_technology、operating_systems、prior_experience、domain_knowledge、working_conditions`。按岗位改变问题内容；前台使用 sections/questions 呈现，与现有八入口和十一档案衔接。

## 正文与档案

- `findings[]`：`{id, title, text, sources[], entity_ids[]}`，用于首页关键判断。
- `sections[]`：`{id, title, kicker?, intro?, blocks[]}`。每个 block 为 `{title?, text?, sources[], entity_ids[], image_ids[], steps[]}`；steps 是 `{title,text,sources[]}` 的有序数组，用于业务与资金流程。
- `questions[]`：`{id, question, answer, why_it_matters?, sources[], evidence[]}`，evidence 为 `{text,sources[],entity_ids[]}`。
- `archives[]`：`{id,title,intro?,entity_ids[],source_ids[],blocks[]}`。引用相同实体记录，不复制一份人物数据。
- `timeline[]`：`{date,title,text,sources[],entity_ids[]}`。
- 首次制作默认使用八个阅读入口、八个问题和十一类档案；按案件改写标题与内容，覆盖状态保存在研究日志。用户明确改变结构时再调整数量。更新既有报告时保留已获认可的目录、ID 与阅读顺序。
- 用户另定核心问题数量时，将原指令与采用理由写入独立日志的 question_structure_override；各题仍须有实质答案和支持。字段见 research-ledger.md。

可选的首页指标与正文图表：

- 顶层 `metrics[]`：`{label, value, detail?, sources[], claim_ids[]?}`。value 是带单位的显示字符串，detail 写时期与范围；优先展示少量最能解释公司的经营指标。
- `block.chart`：`{title, unit, decimals?, rows:[{label, segments:[{name,value}]}], note?, sources[]?, claim_ids[]?}`。value 使用同一单位的非负有限数，decimals 为 0–6 的整数，默认 1；模板绘制同尺度堆叠条形并提供数值详情。不同期间或类别的定义保持可比，负值和不可相加指标改用表格，未知值用文字说明。
- `block.table`：`{headers:[string], rows:[{cells:[string/number], sources[]?, claim_ids[]?}]}`。每行可附出处；使用出处列时 headers 末尾加入“来源”，所有行都提供 sources 数组，使表头与各行列数一致。

图表中的单位、期间、主体范围、来源和分析属性与主张一致。把图形所需数据直接保存在 JSON 中，避免图片里的数字与正文脱节。

## 图片 assets

`{id, path, mime?, alt, caption?, sources[]}`；`path` 相对 JSON 所在目录，或当前系统可读取的绝对本地文件路径。分享 JSON 与图片时优先使用相对路径，并用 `/` 分隔目录，例如 `images/product.png`。在 Windows 上可以使用 `C:/资料/product.png`；使用反斜杠时须遵守 JSON 转义规则。其他系统的盘符、URL 和网络共享路径不作为本地图片路径。构建器将真实已获取图像嵌入 data URI，输出 HTML 不依赖图片服务器。也可直接给 `data_uri`。

保留图像来源、观察日期和标题；优先官网实图、商店截图、产品界面、官方附件。图像不能代替文字来源。关系图和财务图直接由结构化数据生成，不用生成式图像绘制事实。

图片同时承担证据时，在 evidence_manifest 记录实际文件及其派生关系；assets 负责页面展示，证据清单负责留存追溯。

## 时间与金额

注册资本、认缴、实缴、融资宣布/到账、项目预算、政策拟支持、拨付安排、收入、流水、现金余额、现金流、净利润分别存储。人物现职、历史任职、离开转述分别标时间。金额的数值、币种、单位、期间、所属主体、合并范围与来源同时保留。

仅在存在足够可核验输入时建立财务情景模型，保存公式、输入来源、低中高假设和敏感性；模型输出使用明确的情景名称。未知数值使用 null，不填 0。

## 增量更新

保留稳定 ID。更正身份合并需要保存别名与合并依据；替代旧事实保留其历史时间。新增来源回填相关主体、关系、案例、问题和首页判断。

`revision.kind` 使用 `research_update` 或 `presentation_only`。研究更新推进实际复核范围和 meta.snapshot_at/as_of，未重查主张保留原来的访问与统计日期；表现调整只更新 meta.generated_at，保留研究快照及来源访问日。可在 revision 中记录本次更新的 claim_ids 和保留的基线文件身份。

运行 `validate_dossier.py --previous 旧数据.json 新数据.json` 检查消失的实体、关系、来源、图片、章节、问题和档案，以及本次已采用的主张与证据记录；有意替换通过 `revision.retired_ids` 写出 `{kind,id,reason}`，必要时保留 replacement_id。单独添加新章节不能完成更正传播。

## 经营指标面板

在顶层可选数组 `trends` 给出一至多幅图。每图限定一个单位、主体范围与统计定义。单调时间轴用 line，不同对象或不等长窗口用 bar。负值保留符号，空值用 null 并断线。每个有效点的 sources 指向原件，原始分子、分母和算法写入 note 或配套表。需要在正文中查原表时用图片与来源联动。首页摘要来源用 meta.sources。每幅图宜放 2–6 个短标签，过密时拆图或增加明细表。

```json
{"trends":[{"title":"经营活动现金净额","scope":"合并 · 同期","unit":"亿元","decimals":2,"style":"bar","points":[{"label":"上年同期","value":3.2,"sources":["S1"]},{"label":"本期","value":-1.4,"sources":["S2"]}],"note":"两期均为前三季度累计，直接取自合并现金流量表。"}]}
```

示例为合成数。首次生成后检查图、展开原数、点击来源、检索指标、下载 CSV 与离线打印。计算时先用原始精度相减再舍入。来源更正比较基数时优先使用最新同表基数，原值留在档案里。

### 变动拆解

可用 `style: "waterfall"` 展示 3 至 8 项。首尾放上期、本期水平，中间依次放带正负号的变动。每项均填 `label`、未舍入的 `value`、包含原数和计算顺序的 `basis` 及 `sources`。先验起点加变动等于终点。明确其他项的组成，缺数留在普通趋势图。多个因子相乘时说明先固定谁，或用对称分解分摊交互项。读者可点选各项、查原数和导出计算依据。每项标签宜在五个汉字内。

同一组指标应标明样本、单位、分母、时窗和版本。先对照原期分母再观察新分母。期末风险用当日逾期额占比，同批收款速度用统一截止日的回款额除以同一期初余额。按期末余额加权汇总对照组，注明入组条件与组内异常。

占比拆解的单位填 %，起止值按百分数录入，中间差额用百分点。图表、读屏文本和 CSV 按各项分别标注单位。增速或毛利率之差与变动百分比要分开。

## 公司画像与主报告

使用同一份 dossier.json。更新时从已有核定数据迁移，表格、主报告和原始图表同时保留。发布之前逐项核实。可选对象缺失时仍能离线呈现。

| 层级 | 内容与约束 |
| --- | --- |
| meta.root_id | 指向被调查法人。全称由 entities.name 读取，短标题取 short_name。meta.title 写公司名和报告类型。 |
| meta.company | headline 为一句业务定位，profile 写控制、团队、产品和收入来源，summary 概括对公司的综合判断。sources 为直接证据 ID 数组。判断各句分别建立主张并在对应档案列示。 |
| meta.company.links[] | 依次优先放上游股东或实控人、经营负责人、重要子公司、核心产品或客户。每项 edge 指向一条已有当期关系 ID。name 和 label 可缩写对端与关系，方向、口径、比例与原记录一致。至多四条。缺项由构建器筛选，所有其余关系保留在全图。 |
| meta.spotlight | 在[辅助读图规范](report-design.md#公司全景与辅助读图)下选用 deck、routes、contrast。任何辅助图都不改主标题、目录、默认公司图或核读数。 |
| presentation.story | headline、lead、refs、chapters。按公司业务结构安排章节。每章需 title、intro、parts，可带 table 与 watch。parts 每项为 text 与 refs，table 以 headers、rows、refs 表示，每一行是与表头等长的单元格数组。refs 指向公开来源。 |
| presentation.calc[] | name、calculation、value、unit、scope、source_ids。calculation 仅写等号左侧的原式，value 单列复算值。底表同步更新。 |
| presentation.open[] | id、area、name、q、known、refs。分列问题和已核事实，未知保留为空。 |
| presentation.local | 从来源编号到包内相对路径的映射。多页原件可按顺序用顿号列出。 |
| presentation.bank | 从来源编号到含 url 的对象，补充公开原件网址。 |
| reading-register.jsonl | 独立实读登记。只投影本案通过验收且去重的条目，保留问题编号和可公开的核读说明。可为单行增加 public_review_note 以简述可公开的要点，继续使用相同的隐私检查。日志和内部字段不进入读者页。 |

正式主报告仅使用经核实可交付的公开字段。章节与定位数据写进 presentation，构建时同步导出便携正文和证据索引。直接修改 HTML 会留下与输入资料不一致的旧稿，回到 dossier 和本案登记更新后重新构建。
