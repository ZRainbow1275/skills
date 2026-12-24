<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/brand/header-dark.svg">
  <img src="assets/brand/header-light.svg" alt="方寒 · Skills" width="100%">
</picture>

<p align="center">
  <strong>简体中文</strong> &nbsp; / &nbsp; <a href="README.en.md">English</a>
</p>

<p align="center">把日常工作中反复用到的方法，整理成可复用的 AI Skills。</p>

<p align="center">
  <a href="#categories">分类导航</a> &nbsp; · &nbsp;
  <a href="#skills">技能目录</a> &nbsp; · &nbsp;
  <a href="#updates">更新记录</a> &nbsp; · &nbsp;
  <a href="#previews">作品预览</a> &nbsp; · &nbsp;
  <a href="#maintain">添加与维护</a>
</p>

<a id="categories"></a>

## 分类导航

<table>
<tr>
<td width="600" valign="top">
  <sub>01 / LEGAL</sub><br>
  <h3><a href="skills/legal/">法律与合规 →</a></h3>
  <p>法规与判例检索、合规分析、法律写作。</p>
</td>
<td width="600" valign="top">
  <sub>02 / DEVELOPMENT</sub><br>
  <h3><a href="skills/development/">技术与开发 →</a></h3>
  <p>软件开发、调试、部署与自动化。</p>
</td>
</tr>
<tr>
<td width="600" valign="top">
  <sub>03 / OPERATIONS</sub><br>
  <h3><a href="skills/operations/">公司与产品运营 →</a></h3>
  <p>竞品分析、活动策划、用户增长与业务流程。</p>
</td>
<td width="600" valign="top">
  <sub>04 / INVESTIGATION</sub><br>
  <h3><a href="skills/investigation/">公司调查 →</a></h3>
  <p>核验公司主体、股权、人物与产品运营。</p>
</td>
</tr>
<tr>
<td width="600" valign="top">
  <sub>05 / RESEARCH</sub><br>
  <h3><a href="skills/research/">学术研究 →</a></h3>
  <p>文献整理、研究设计、论文与课题申报。</p>
</td>
<td width="600" valign="top">
  <sub>06 / PUBLISHING</sub><br>
  <h3><a href="skills/publishing/">写作与发布 →</a></h3>
  <p>写作编辑、注释排版与多平台发布。</p>
</td>
</tr>
<tr>
<td width="600" valign="top">
  <sub>07 / DESIGN</sub><br>
  <h3><a href="skills/design/">设计与视觉 →</a></h3>
  <p>封面配图、信息图、视觉策划与交互展示。</p>
</td>
<td width="600" valign="top">
  <sub>＋ / CONTRIBUTE</sub><br>
  <h3><a href="docs/maintenance.md">添加或更新 Skill →</a></h3>
  <p>提供技能文件与用途，交给 AI 归类、整理和提交。</p>
</td>
</tr>
</table>

<a id="skills"></a>

## 技能目录

| 分类 | Skill | 解决的问题 | 产出 |
| --- | --- | --- | --- |
| [公司与产品运营](skills/operations/) | [产业情报](skills/operations/build-industry-intelligence/SKILL.md) | 追踪不同市场的产品增长、竞品动向与用户需求，用原始资料核对判断。 | 离线交互式 HTML 周报、数据表、SVG 图表与来源索引 |
| [公司调查](skills/investigation/) | [公司深度背景调查](skills/investigation/company-background-investigation/SKILL.md) | 核验公司主体、人物、股权、资金与产品运营，为入职、合作和投资研究建立可追溯的事实基础。 | 离线交互式 HTML、四种关系视图、结构化调查数据与证据清单 |

<a id="updates"></a>

## 更新记录

### 产业情报 · 首次收录

- **2026-12-24**　试着说「我想研究乘用车行业」。Skill 会先问你关注哪个市场、哪段时间、要做什么决策和打算精读多少篇不同的原文，再编制周报、月报或专题报告。见[任务示例](skills/operations/build-industry-intelligence/references/prompts.md)。

### 公司深度背景调查 · 版本时间线

- **2026-12-23**　[**2.0**](https://github.com/ZRainbow1275/skills/commit/5636a03bed16a83f585022e54e9ee7c6642a58ab)　扩展国内搜索，细化十二步尽调流程，新增四种联动视图。同期上线华发集团与追觅科技两份交互报告。
- **2026-11-17**　[**1.0**](https://github.com/ZRainbow1275/skills/commit/9176067303da20996ac3057f71da173de799f5d2)　首次收录公司调查 Skill，提供离线交互报告、关系图谱、结构化数据与证据清单，展示 DeepSeek、Tipsy 和 MiniMax 三个案例。

### 2.0 · 十二项升级

| 升级方向 | 主要增强 |
| --- | --- |
| **01 国内搜索能力** | 增加 16 项平台与来源配置，覆盖小红书、微信公众号、知乎、今日头条、企查查、天眼查等。 |
| **02 上手与成本控制** | 启动采集前确认调查范围、目标公司和每家公司核读篇数，控制检索规模与资源投入。 |
| **03 专业尽调 SOP** | 细化为十二步调查流程，引入交叉验证、反向调查、异常样本核查和证据追踪。 |
| **04 信息可视化** | 新增板图、剖面、轨迹、关系网四种联动视图，保留原有自由拖动网络。 |
| **05 行业自适应调查** | 根据企业经营模式调整调查栏目，支持制造、软件、投资、地产、水产、土地租赁等业务。 |
| **06 产品与团队研究** | 在关系图谱下设置独立的「业务与团队」入口，展示产品、渠道、人物、履历与组织变化。 |
| **07 问题与案例追踪** | 记录事件起因、发展、回应、最新进展、证据分歧和下一步核查方向。 |
| **08 财务分析与复算** | 增加瀑布图、原数表、金额复算、经营差异拆解和多情景分析。 |
| **09 原始证据呈现** | 支持报告原页、局部裁图、重点标注、图片放大和来源定位。 |
| **10 UI 与 UX 重构** | 公司主体首页、品牌图片、组件化按钮、移动端适配、键盘操作及统一视觉层级。 |
| **11 MCP 与工具扩展** | 增加 MCP、CLI、API 和 OpenCLI 等接入路径，按平台授权条件使用。 |
| **12 工程化与品牌体系** | 增加运行脚本、测试、示例、验收规范及统一的方寒 Skills 品牌署名。 |

**试用四种视图**：华发集团的[板图（界面名「版图」）](https://research.zrainbow1257.com/reports/huafa-group/read/?view=board#network)和[剖面](https://research.zrainbow1257.com/reports/huafa-group/read/?view=slice#network) · 追觅科技的[轨迹](https://research.zrainbow1257.com/reports/dreame/read/?view=trace#network)和[关系网](https://research.zrainbow1257.com/reports/dreame/read/?view=net#network)

**开始调查**：说明目标公司、调查目的、范围和每家公司要核读的去重全文篇数。已有材料可以直接核读。详见[十二步尽调 SOP](skills/investigation/company-background-investigation/references/deep-investigation-sop.md)。

**国内平台接入**：可复用宿主已授权的搜索工具或 MCP。使用 `collect` 或 `resume` 采集时，需另装配套 Skill `research-cn-platforms`，并按平台要求登录。详见[接入说明](skills/investigation/company-background-investigation/references/runtime-adapters.md)。

<a id="previews"></a>

## 作品预览

### [产业情报](skills/operations/build-industry-intelligence/SKILL.md)

在《中国乘用车产业周报》的车型热力图中切换规模与增速，再到原件馆核对原数表。打开《AIRP 产业周报》，对比产品的安装增长与收入估算，再看 Tipsy 的四组广告素材。

[![中国乘用车产业周报：本周判断与零售、批发增量瀑布图](assets/previews/build-industry-intelligence.png)](skills/operations/build-industry-intelligence/SKILL.md)

Skill 支持离线出刊。以下两期公开周报仅供在线阅读：

[中国乘用车产业周报（2026 年 12 月 14–20 日）](https://research.zrainbow1257.com/reports/auto-20261220/) · [AIRP 产业周报（2026 年 11 月 30 日–12 月 6 日）](https://research.zrainbow1257.com/reports/airp-weekly-20261206/)

### [公司深度背景调查](skills/investigation/company-background-investigation/SKILL.md)

从珠海市国资委到华发集团，沿「版图」查持股关系，再切换到「轨迹」，对照郭瑾在华发集团与光库科技的任职记录。

[![华发集团版图：股权、人物任职与关联企业](assets/previews/company-background-investigation.png)](skills/investigation/company-background-investigation/SKILL.md)

[切换查看 2.0 案例](https://research.zrainbow1257.com/)：[华发集团](https://research.zrainbow1257.com/reports/huafa-group/) · [追觅科技](https://research.zrainbow1257.com/reports/dreame/)

往期案例：[DeepSeek](https://research.zrainbow1257.com/reports/deepseek/) · [Tipsy](https://research.zrainbow1257.com/reports/tipsy/) · [MiniMax](https://research.zrainbow1257.com/reports/minimax/)

<a id="maintain"></a>

## 添加与维护

把技能文件夹、ZIP 或 `SKILL.md` 交给 AI，附上仓库链接，按维护说明归类、更新双语目录并提交。

[添加与传输 →](docs/maintenance.md) &nbsp; · &nbsp; [维护规则](AGENTS.md)


## Thanks
[Linux Do](https://linux.do) 社区的帮助

<a id="support"></a>

## 支持与交流

我正在筹划自己的品牌，也为一路关注我的成长和作品的朋友们准备了一个微信群。

我会亲自筛选群里分享的信息，用心维护讨论氛围。希望大家在这里能读到专业、独到的见解，也能自在地交流不同看法。

如果您感兴趣，欢迎搜索我的微信号 **`niceday1257`**，或扫描下方二维码添加我为好友。跟我说一声想进群，我来邀请您。

<img src="assets/wechat.jpg" alt="微信添加好友二维码，微信号 niceday1257" width="260">
