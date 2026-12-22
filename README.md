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
| [公司调查](skills/investigation/) | [公司深度背景调查](skills/investigation/company-background-investigation/SKILL.md) | 核验公司主体、人物、股权、资金与产品运营，为入职、合作和投资研究建立可追溯的事实基础。 | 离线交互式 HTML、四种关系视图、结构化调查数据与证据清单 |

### 公司深度背景调查 2.0 更新

1. 加强国内搜索功能，支持小红书、微信公众号、知乎、今日头条、企查查、天眼查等国内社交信息平台。
2. 加强信息可视化，增加「版图」、「剖面」、「轨迹」视图，让公司间的关系更加明确清晰。
3. 优化调查 SOP，更加细致与完善，细化调查内容与原件反馈。
4. 优化上手指引。
5. 支持 MCP、Skills 的接入，并加强可拓展性。

**开始调查**：请说明目标公司、调查目的和每家公司要采集的去重全文篇数。检索国内平台可复用宿主已授权的搜索工具或 MCP；使用 `collect` 或 `resume` 采集时，需另装配套 Skill `research-cn-platforms`，并按平台要求登录。已有材料可直接核读。详见[接入说明](skills/investigation/company-background-investigation/references/runtime-adapters.md)。

<a id="previews"></a>

## 作品预览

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
